"""Generate the mock company's AI usage, seats, budgets and lookup tables.

Volumes are invented (config/*.csv, config/company.json). Prices are real: every usage row
is priced at the LiteLLM list price in effect for that model in that month. The use-case mix
of the company's API traffic is nudged toward the Anthropic Economic Index 1P API mix.

Run from the POC folder after build_price_history.py:
    python -I build\\build_mock_company.py --root .
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import json
import math
import os
import random
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pricing  # noqa: E402

AEI_FILE = os.path.join("raw", "economic_index", "release_2026_06_26", "data", "aei_1p_api_2026-06-26.csv")
AEI_CALIBRATION_WINDOW = (dt.date(2026, 4, 1), dt.date(2026, 5, 31))
AEI_NUDGE = 0.5  # 0 = keep the company's own mix, 1 = match the Economic Index mix exactly
AEI_MAX_FACTOR = 2.0  # cap on how far one topic's volume is scaled either way
DAU_RATIO = 0.55  # share of a month's active seat holders who use the assistant on a workday
OPENROUTER_DAILY = os.path.join("..", "OpenRouter", "openrouter_daily_model_tokens.csv")

USAGE_TYPES = [
    ("Chat assistant", "Included in seat license", "Employees chatting in an enterprise assistant. Paid by seat; tokens shown at API list-price value."),
    ("Coding agent", "Pay-per-token API", "Agentic coding tools billed per token."),
    ("Internal app", "Pay-per-token API", "Company-built apps calling a model API in real time."),
    ("Batch job", "Pay-per-token API", "Jobs sent through a provider's batch API at a discount, results within 24 hours."),
    ("Agent workflow", "Pay-per-token API", "Multi-step agents that call tools and the model many times per task."),
    ("Embeddings", "Pay-per-token API", "Turning documents into vectors for search."),
    ("Image generation", "Pay-per-token API", "Images priced per image."),
]


# ----------------------------------------------------------------------------- helpers

def d(s):
    return dt.date.fromisoformat(s) if s else None


def month_start(day):
    return day.replace(day=1)


def add_months(day, n):
    y, m = divmod(day.month - 1 + n, 12)
    return dt.date(day.year + y, m + 1, 1)


def months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month)


def daterange(a, b):
    for i in range((b - a).days + 1):
        yield a + dt.timedelta(days=i)


def fnum(v, default=0.0):
    try:
        return float(v) if v not in (None, "") else default
    except ValueError:
        return default


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return ("%.6f" % v).rstrip("0").rstrip(".")
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        n = 0
        for r in rows:
            w.writerow([fmt(r.get(c)) for c in cols])
            n += 1
    print(f"  {os.path.basename(path)}: {n} rows")
    return n


class Noise:
    def __init__(self, seed):
        self.seed = seed

    def rng(self, *parts):
        return random.Random(zlib.crc32("|".join(map(str, parts)).encode()) ^ self.seed)

    def lognormal(self, sigma, *parts):
        return math.exp(self.rng(*parts).gauss(0.0, sigma) - sigma * sigma / 2)

    def round(self, x, *parts):
        base = math.floor(x)
        return base + (1 if self.rng("round", *parts).random() < x - base else 0)


def ramp(day, start, days):
    """Smooth 0 -> 1 S-curve starting at `start` over `days`."""
    if start is None or day < start:
        return 0.0
    if not days:
        return 1.0
    x = (day - start).days / days
    if x >= 1.5:
        return 1.0
    lo, hi = 1 / (1 + math.exp(5)), 1 / (1 + math.exp(-5))
    return min(1.0, max(0.0, (1 / (1 + math.exp(-10 * (x - 0.5))) - lo) / (hi - lo)))


# ----------------------------------------------------------------------------- calendar

def nth_weekday(year, month, weekday, n):
    first = dt.date(year, month, 1)
    shift = (weekday - first.weekday()) % 7
    return first + dt.timedelta(days=shift + 7 * (n - 1))


def last_weekday(year, month, weekday):
    nxt = add_months(dt.date(year, month, 1), 1)
    last = nxt - dt.timedelta(days=1)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def observed(day):
    if day.weekday() == 5:
        return day - dt.timedelta(days=1)
    if day.weekday() == 6:
        return day + dt.timedelta(days=1)
    return day


def us_holidays(year):
    h = {
        observed(dt.date(year, 1, 1)): "New Year's Day",
        nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        nth_weekday(year, 2, 0, 3): "Presidents' Day",
        last_weekday(year, 5, 0): "Memorial Day",
        observed(dt.date(year, 6, 19)): "Juneteenth",
        observed(dt.date(year, 7, 4)): "Independence Day",
        nth_weekday(year, 9, 0, 1): "Labor Day",
        nth_weekday(year, 11, 3, 4): "Thanksgiving",
        observed(dt.date(year, 12, 25)): "Christmas Day",
    }
    h[nth_weekday(year, 11, 3, 4) + dt.timedelta(days=1)] = "Day after Thanksgiving"
    return h


class Calendar:
    def __init__(self, start, end):
        self.holidays = {}
        for y in range(start.year, end.year + 1):
            self.holidays.update(us_holidays(y))

    def is_weekend(self, day):
        return day.weekday() >= 5

    def is_holiday(self, day):
        return day in self.holidays

    def is_workday(self, day):
        return not self.is_weekend(day) and not self.is_holiday(day)

    def is_shutdown(self, day):
        return (day.month == 12 and day.day >= 24) or (day.month == 1 and day.day == 2)

    def workday_of_month(self, day):
        n = 0
        for x in daterange(day.replace(day=1), day):
            if self.is_workday(x):
                n += 1
        return n if self.is_workday(day) else 0


# ----------------------------------------------------------------------------- config

def load_config(root):
    with open(os.path.join(root, "config", "company.json"), encoding="utf-8") as fh:
        company = json.load(fh)
    with open(os.path.join(root, "config", "model_roadmap.csv"), encoding="utf-8") as fh:
        roadmap = list(csv.DictReader(fh))
    with open(os.path.join(root, "config", "use_cases.csv"), encoding="utf-8") as fh:
        use_cases = list(csv.DictReader(fh))
    with open(os.path.join(root, "config", "use_case_departments.csv"), encoding="utf-8") as fh:
        uc_depts = collections.defaultdict(list)
        for r in csv.DictReader(fh):
            uc_depts[r["use_case_id"]].append(r)
    return company, roadmap, use_cases, uc_depts


def parse_mix(spec):
    out = []
    for part in (spec or "").split("|"):
        if part.strip():
            slot, _, share = part.partition(":")
            out.append((slot.strip(), float(share)))
    return out


# ----------------------------------------------------------------------------- prices

class PriceBook:
    """Price of each roadmap model at any date, from the monthly LiteLLM snapshots."""

    def __init__(self, raw_root, keys):
        self.snaps = pricing.snapshots(raw_root)
        self.series = collections.defaultdict(list)  # key -> [(snapshot_date, row)]
        for s in self.snaps:
            data = pricing.load_snapshot(raw_root, s["snapshot_date"])
            for key in keys:
                spec = data.get(key)
                if spec:
                    row = pricing.price_row(key, spec)
                    if row:
                        self.series[key].append((d(s["snapshot_date"]), row))
        missing = [k for k in keys if not self.series.get(k)]
        if missing:
            raise SystemExit(f"No LiteLLM price found for: {missing}")
        self.cache = {}

    def at(self, key, day):
        ck = (key, day if day.day == 1 else month_start(day) if day < dt.date(2026, 12, 9) else day)
        if ck in self.cache:
            return self.cache[ck]
        ser = self.series[key]
        dates = [s for s, _ in ser]
        i = bisect.bisect_right(dates, day) - 1
        if i >= 0:
            res = (ser[i][0], ser[i][1], False)
        else:
            res = (ser[0][0], ser[0][1], True)
        self.cache[ck] = res
        return res

    def latest(self, key):
        return self.series[key][-1]

    def first(self, key):
        return self.series[key][0]


# ----------------------------------------------------------------------------- model slots

class Roadmap:
    def __init__(self, rows, ramp_days):
        self.ramp_days = ramp_days
        self.slots = collections.defaultdict(list)
        self.models = {}
        for r in rows:
            entry = {
                "slot": r["slot"], "slot_label": r["slot_label"], "tier": r["tier"],
                "fallback_slot": r["fallback_slot"] or None, "adopt_date": d(r["adopt_date"]),
                "model_key": r["litellm_key"], "model_name": r["model_display_name"], "vendor": r["vendor"],
                "reasoning_ratio": fnum(r["reasoning_ratio"]), "openrouter_permaslug": r["openrouter_permaslug"],
            }
            self.slots[r["slot"]].append(entry)
            self.models[entry["model_key"]] = entry
        for v in self.slots.values():
            v.sort(key=lambda e: e["adopt_date"])

    def mix(self, slot, day):
        seq = self.slots[slot]
        if day < seq[0]["adopt_date"]:
            fb = seq[0]["fallback_slot"]
            return self.mix(fb, day) if fb else [(seq[0], 1.0)]
        i = max(j for j, e in enumerate(seq) if e["adopt_date"] <= day)
        cur = seq[i]
        if i > 0:
            frac = (day - cur["adopt_date"]).days / self.ramp_days
            if frac < 1:
                return [(seq[i - 1], 1 - frac), (cur, frac)]
        elif cur["fallback_slot"]:
            frac = (day - cur["adopt_date"]).days / self.ramp_days
            if frac < 1:
                return [(e, s * (1 - frac)) for e, s in self.mix(cur["fallback_slot"], day)] + [(cur, frac)]
        return [(cur, 1.0)]


# ----------------------------------------------------------------------------- company

class Company:
    def __init__(self, cfg, cal):
        self.cfg = cfg
        self.cal = cal
        self.start = d(cfg["start_date"])
        self.end = d(cfg["end_date"])
        self.budget_end = d(cfg["budget_end_date"])
        self.depts = cfg["departments"]
        self.dept = {x["department"]: x for x in self.depts}
        self.months = []
        m = month_start(self.start)
        while m <= self.budget_end:
            self.months.append(m)
            m = add_months(m, 1)

    def headcount(self, dept, day):
        x = self.dept[dept]
        i = months_between(self.months[0], month_start(day))
        n = len(self.months) - 1
        return round(x["headcount_start"] + (x["headcount_end"] - x["headcount_start"]) * min(i, n) / n)


class Seats:
    """Assigned and active seats per product, department and month."""

    def __init__(self, company, noise):
        self.company = company
        self.noise = noise
        self.rows = []
        self.active = {}  # (product_id, dept, month) -> active seats
        for p in company.cfg["seat_products"]:
            self._build(p)

    def coverage(self, p, dept, day):
        cov = 0.0
        for ph in p["phases"]:
            start = d(ph["from"])
            if day < start:
                break
            c = ph["coverage"]
            target = c.get(dept, c.get("*"))
            if target is None:
                continue
            r = ph.get("ramp_days", 0)
            frac = 1.0 if not r else min(1.0, (day - start).days / r)
            cov = cov + (target - cov) * frac
        return cov

    def _build(self, p):
        first = d(p["phases"][0]["from"])
        pilot_end = d(p["phases"][1]["from"]) if len(p["phases"]) > 1 else None
        true_up = d(p.get("true_up_date"))
        span = max(1, months_between(month_start(first), month_start(self.company.end)))
        for m in self.company.months:
            if add_months(m, 1) <= first:
                continue
            mid = m.replace(day=15)
            for x in self.company.depts:
                dept = x["department"]
                hc = self.company.headcount(dept, mid)
                assigned = round(hc * self.coverage(p, dept, mid))
                if assigned <= 0:
                    continue
                prog = min(1.0, max(0.0, months_between(month_start(first), m) / span))
                util = p["utilization_start"] + (p["utilization_end"] - p["utilization_start"]) * prog
                if pilot_end and m < pilot_end:
                    util = max(util, 0.85)
                util *= math.sqrt(x["chat_rate_mult"])
                util *= self.noise.lognormal(0.03, "util", p["product_id"], dept, m)
                util = min(util, 0.97)
                active = round(assigned * util)
                if true_up and m >= true_up:
                    assigned = min(assigned, math.ceil(active * p["true_up_headroom"]))
                self.active[(p["product_id"], dept, m)] = active
                self.rows.append({
                    "month": m, "department": dept, "product_id": p["product_id"], "product": p["product"],
                    "vendor": p["vendor"], "headcount": self.company.headcount(dept, m),
                    "seats_assigned": assigned, "seats_active": active,
                    "utilization": round(active / assigned, 4) if assigned else None,
                    "price_per_seat_usd": p["price_per_seat_month"],
                    "seat_cost_usd": float(assigned * p["price_per_seat_month"]),
                    "is_complete_month": add_months(m, 1) <= self.company.end + dt.timedelta(days=1),
                    "price_note": p.get("price_note", ""),
                })


# ----------------------------------------------------------------------------- volume

class VolumeModel:
    def __init__(self, company, seats, cal, noise, use_cases, uc_depts):
        self.c = company
        self.seats = seats
        self.cal = cal
        self.noise = noise
        self.ucs = use_cases
        self.uc_depts = uc_depts
        self.campaigns = [(d(x["start"]), d(x["end"]), x["multiplier"]) for x in company.cfg["campaigns"]]
        self.fixed_scale = float(company.cfg.get("fixed_volume_scale", 1.0))
        self.incidents = collections.defaultdict(list)
        for x in company.cfg["incidents"]:
            self.incidents[x["use_case_id"]].append((d(x["start"]), d(x["end"]), x["multiplier"]))

    def adoption(self, uc, day):
        go = d(uc["go_live"])
        r = int(fnum(uc["ramp_days"]))
        pilot_until = d(uc["pilot_until"])
        if pilot_until:
            share = fnum(uc["pilot_share"])
            if day < pilot_until:
                return share * ramp(day, go, r)
            return share + (1 - share) * ramp(day, pilot_until, int(fnum(uc["rollout_ramp_days"])))
        return ramp(day, go, r)

    def rate(self, uc, day):
        go = d(uc["go_live"])
        months = max(0.0, (day - go).days / 30.44)
        g = fnum(uc["rate_growth_monthly"])
        return fnum(uc["base_rate"]) * min(fnum(uc["rate_growth_cap"], 1.0), (1 + g) ** months)

    def calendar_factor(self, uc, day, user_driven):
        cal = self.cal
        wf = fnum(uc["weekend_factor"], 0.1)
        if cal.is_weekend(day):
            f = wf
        elif cal.is_holiday(day):
            f = min(wf, 0.25) if user_driven else wf
        else:
            f = 1.0
            if user_driven and cal.is_shutdown(day):
                f = 0.45
        if user_driven and day.month in (7, 8):
            f *= 0.93
        s = uc["seasonality"]
        if s == "support_q4" and ((day.month == 11 and day.day >= 15) or (day.month == 12 and day.day <= 20)):
            f *= 1.2
        elif s == "sales_quarter_end" and day.month in (3, 6, 9, 12) and day.day >= 21:
            f *= 1.25
        elif s == "finance_close" and not cal.is_weekend(day):
            f *= 2.8 if 0 < cal.workday_of_month(day) <= 5 else 0.7
        elif s == "campaign":
            for a, b, mult in self.campaigns:
                if a <= day <= b:
                    f *= mult
        for a, b, mult in self.incidents.get(uc["use_case_id"], []):
            if a <= day <= b:
                f *= mult
        return f

    def generate(self):
        """Return {(uc_id, dept, day): (requests, active_users_or_None)} before calibration."""
        out = {}
        for uc in self.ucs:
            ucid = uc["use_case_id"]
            go = d(uc["go_live"])
            last = min(self.c.end, d(uc["end_date"]) or self.c.end)
            driver = uc["driver"]
            if driver.startswith("seat:"):
                product = driver.split(":", 1)[1]
                depts = [(x["department"], 1.0, x["chat_rate_mult"]) for x in self.c.depts]
            else:
                depts = [(r["department"], fnum(r["eligible_share"]), fnum(r["rate_multiplier"], 1.0))
                         for r in self.uc_depts[ucid]]
            user_driven = driver.startswith("seat:") or driver in ("users", "headcount")
            for day in daterange(max(go, self.c.start), last):
                adopt = self.adoption(uc, day) if not driver.startswith("seat:") else 1.0
                if adopt <= 0:
                    continue
                rate = self.rate(uc, day)
                calf = self.calendar_factor(uc, day, user_driven)
                for dept, elig, mult in depts:
                    users = None
                    if driver.startswith("seat:"):
                        mau = self.seats.active.get((product, dept, month_start(day)), 0)
                        if not mau:
                            continue
                        users = mau * DAU_RATIO
                        req = users * rate * mult
                    elif driver == "users":
                        users = self.c.headcount(dept, day) * elig * adopt
                        req = users * rate * mult
                    elif driver == "headcount":
                        req = self.c.headcount(dept, day) * elig * rate * mult * adopt
                    else:  # fixed: system-driven volume, scaled to company size
                        req = rate * elig * adopt * self.fixed_scale
                    req *= calf * self.noise.lognormal(0.12, "vol", ucid, dept, day)
                    if req > 0:
                        out[(ucid, dept, day)] = [req, users]
        return out


def load_aei(root):
    """Average Apr-May 2026 values from the Economic Index 1P API file."""
    path = os.path.join(root, AEI_FILE)
    topics = collections.defaultdict(list)
    soc = collections.defaultdict(lambda: collections.defaultdict(list))
    soc_names = {}
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["category_name"] == "request" and r["hierarchy_level"] == "2" and r["metric_id"] == "pct":
                topics[r["node_name"]].append(float(r["value"]))
            elif r["category_name"] == "soc_occupation" and r["hierarchy_level"] == "1":
                soc[r["node_external_id"]][r["metric_id"]].append(float(r["value"]))
                soc_names[r["node_external_id"]] = r["node_name"]
    topic_avg = {k: sum(v) / len(v) for k, v in topics.items()}
    soc_avg = {k: {m: sum(v) / len(v) for m, v in ms.items()} for k, ms in soc.items()}
    return topic_avg, soc_avg, soc_names


def calibrate(volumes, use_cases, topic_avg):
    """Nudge each AEI topic's share of the company's API requests toward the Economic Index mix."""
    a, b = AEI_CALIBRATION_WINDOW
    uc_topic = {u["use_case_id"]: u["aei_topic"] for u in use_cases if u["calibrate"] == "TRUE" and u["aei_topic"]}
    raw = collections.Counter()
    for (ucid, _dept, day), (req, _u) in volumes.items():
        if ucid in uc_topic and a <= day <= b:
            raw[uc_topic[ucid]] += req
    total = sum(raw.values())
    mapped = {t: topic_avg.get(t, 0.0) for t in raw}
    tsum = sum(mapped.values())
    factors = {}
    for t, r in raw.items():
        target = mapped[t] / tsum
        share = r / total
        factors[t] = (target / share) ** AEI_NUDGE if share > 0 and target > 0 else 1.0
    for t in factors:  # nudge at most x2 or /2 per topic
        factors[t] = min(AEI_MAX_FACTOR, max(1 / AEI_MAX_FACTOR, factors[t]))
    k = total / sum(raw[t] * factors[t] for t in raw)
    for t in factors:
        factors[t] *= k
    for key, val in volumes.items():
        t = uc_topic.get(key[0])
        if t:
            val[0] *= factors[t]
    report = []
    for t in sorted(raw, key=lambda t: -mapped[t]):
        report.append({"topic": t, "aei_share_pct": topic_avg.get(t), "aei_share_of_mapped_topics": mapped[t] / tsum,
                       "company_share_before_nudge": raw[t] / total,
                       "company_share_after_nudge": raw[t] * factors[t] / (total), "volume_factor": factors[t]})
    return factors, report


# ----------------------------------------------------------------------------- usage rows

def build_usage(company, cal, noise, volumes, use_cases, roadmap, prices):
    cfg = company.cfg
    caching = d(cfg["caching_rollout_date"])
    routing = d(cfg["model_routing_date"])
    fallback_batch = cfg["batch_discount_fallback"]
    ucs = {u["use_case_id"]: u for u in use_cases}
    rows = []
    for (ucid, dept, day), (req_total, _users) in sorted(volumes.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1])):
        uc = ucs[ucid]
        mix = parse_mix(uc["slots"])
        if uc["slots_change_date"] and day >= d(uc["slots_change_date"]):
            mix = parse_mix(uc["slots_after_change"])
        if uc["routing_slots"] and day >= routing:
            mix = parse_mix(uc["routing_slots"])
        weights = collections.defaultdict(float)
        entries = {}
        for slot, share in mix:
            for e, s in roadmap.mix(slot, day):
                weights[e["model_key"]] += share * s
                entries[e["model_key"]] = e
        batch_from = d(uc["batch_from"])
        is_batch = bool(batch_from and day >= batch_from)
        usage_type = "Batch job" if is_batch else uc["usage_type"]
        billing = "Included in seat license" if usage_type == "Chat assistant" else "Pay-per-token API"
        cache_hit = fnum(uc["cache_hit_after_rollout"]) if day >= caching else fnum(uc["cache_hit"])
        write_rate = fnum(uc["cache_write_rate"])
        per_task = fnum(uc["requests_per_task"], 0)
        img_per_req = fnum(uc["images_per_request"], 0)
        for key, w in sorted(weights.items()):
            requests = noise.round(req_total * w, "req", ucid, dept, day, key)
            if requests <= 0:
                continue
            e = entries[key]
            snap, p, backfilled = prices.at(key, day)
            n_in = noise.lognormal(0.08, "tin", ucid, dept, day, key)
            n_out = noise.lognormal(0.10, "tout", ucid, dept, day, key)
            images = round(requests * img_per_req) if img_per_req else 0
            input_tokens = round(requests * fnum(uc["input_tokens"]) * n_in)
            output_tokens = round(requests * fnum(uc["output_tokens"]) * n_out)
            p_in = p["price_input_per_1m"] or 0.0
            p_out = p["price_output_per_1m"] or 0.0
            p_cr = p["price_cache_read_per_1m"]
            p_cw = p["price_cache_write_per_1m"]
            cached = round(input_tokens * cache_hit) if p_cr is not None else 0
            cwrite = round(input_tokens * write_rate) if p_cw is not None else 0
            cwrite = min(cwrite, input_tokens - cached)
            uncached = input_tokens - cached - cwrite
            reasoning = round(output_tokens * e["reasoning_ratio"])
            p_reason = p["price_reasoning_output_per_1m"] or p_out

            def cost(batch):
                bi = p["price_batch_input_per_1m"] if p["price_batch_input_per_1m"] is not None else p_in * fallback_batch
                bo = p["price_batch_output_per_1m"] if p["price_batch_output_per_1m"] is not None else p_out * fallback_batch
                fi, fo = (bi, bo) if batch else (p_in, p_out)
                scale = (fi / p_in) if (batch and p_in) else 1.0
                fr = p_reason * (fo / p_out if p_out else 1.0)
                c = uncached * fi + output_tokens * fo + reasoning * fr
                c += cached * ((p_cr if p_cr is not None else p_in) * scale)
                c += cwrite * ((p_cw if p_cw is not None else p_in) * scale)
                c = c / 1e6
                if images and p["price_per_image"] is not None:
                    c += images * p["price_per_image"]
                return c, scale

            list_cost, scale = cost(is_batch)
            std_cost, _ = cost(False)
            cache_savings = cached * (p_in - (p_cr if p_cr is not None else p_in)) * scale / 1e6
            rows.append({
                "date": day, "department": dept, "use_case_id": ucid, "use_case": uc["use_case"],
                "usage_type": usage_type, "billing_type": billing, "vendor": e["vendor"],
                "provider_group": p["provider_group"], "model_key": key, "model_name": e["model_name"],
                "model_tier": e["tier"], "slot": e["slot"], "is_batch": is_batch,
                "requests": requests, "tasks": round(requests / per_task, 2) if per_task else None,
                "input_tokens": input_tokens, "cached_input_tokens": cached, "cache_write_tokens": cwrite,
                "output_tokens": output_tokens, "reasoning_tokens": reasoning,
                "total_tokens": input_tokens + output_tokens + reasoning, "images": images,
                "api_cost_usd": round(list_cost, 6) if billing == "Pay-per-token API" else 0.0,
                "list_price_value_usd": round(list_cost, 6),
                "cache_savings_usd": round(cache_savings, 6),
                "batch_savings_usd": round(std_cost - list_cost, 6) if is_batch else 0.0,
                "price_snapshot_date": snap, "price_backfilled": backfilled,
            })
    return rows


# ----------------------------------------------------------------------------- budgets

def build_budget(company, spend_by_dept_month, noise, projects=None):
    """Monthly AI budget per department. `projects` holds the cost of planned one-off jobs (use cases with an
    end date) by (department, month); they are budgeted at 95% of what they ended up costing."""
    projects = projects or {}
    cfg = company.cfg["budget"]
    out = []
    months25 = [m for m in company.months if m.year == 2025]
    months26 = [m for m in company.months if m.year == 2026]

    def bias(table, dept):
        return table.get(dept, table.get("*", 1.0))

    for x in company.depts:
        dept = x["department"]
        act = [spend_by_dept_month.get((dept, m), 0.0) for m in months25]
        for i, m in enumerate(months25):
            # FY2025 plan: the rollout curve as planned, i.e. a 3-month median of actuals (robust to one-off spikes)
            window = sorted(act[max(0, i - 1):i + 2])
            plan = window[len(window) // 2] * bias(cfg["fy2025_bias"], dept)
            plan *= noise.lognormal(0.06, "bud", dept, m)
            out.append({"month": m, "department": dept, "fiscal_year": 2025, "headcount": company.headcount(dept, m),
                        "budget_usd": round(plan, -1)})
        q4 = [spend_by_dept_month.get((dept, m), 0) for m in months25[-3:]]
        base = sum(q4) / 3 * bias(cfg["fy2026_bias"], dept)
        for i, m in enumerate(months26):
            plan = base * (1 + cfg["fy2026_annual_growth"] * (i + 1) / 12)
            plan *= noise.lognormal(0.03, "bud", dept, m)
            plan += 0.95 * projects.get((dept, m), 0.0)
            out.append({"month": m, "department": dept, "fiscal_year": 2026, "headcount": company.headcount(dept, m),
                        "budget_usd": round(plan, -1)})
    return out


# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = a.root
    out_dir = os.path.join(root, "data")
    os.makedirs(out_dir, exist_ok=True)

    cfg, roadmap_rows, use_cases, uc_depts = load_config(root)
    noise = Noise(cfg["random_seed"])
    company = Company(cfg, None)
    cal = Calendar(company.months[0], company.budget_end)
    company.cal = cal
    roadmap = Roadmap(roadmap_rows, cfg["model_migration_ramp_days"])
    print("Loading prices for", len(roadmap.models), "roadmap models ...")
    prices = PriceBook(os.path.join(root, "raw", "litellm"), list(roadmap.models))

    seats = Seats(company, noise)
    vm = VolumeModel(company, seats, cal, noise, use_cases, uc_depts)
    volumes = vm.generate()
    topic_avg, soc_avg, soc_names = load_aei(root)
    factors, topic_report = calibrate(volumes, use_cases, topic_avg)
    # departments that use AI more than the base rates, applied after the nudge so the nudge can't undo it
    boost = {k: float(v) for k, v in cfg.get("usage_multiplier", {}).items() if not k.startswith("_")}
    for (_ucid, dept, _day), val in volumes.items():
        if dept in boost:
            val[0] *= boost[dept]
    usage = build_usage(company, cal, noise, volumes, use_cases, roadmap, prices)

    # ---- fact: usage daily
    usage_cols = ["date", "department", "use_case_id", "use_case", "usage_type", "billing_type", "vendor",
                  "provider_group", "model_key", "model_name", "model_tier", "slot", "is_batch", "requests", "tasks",
                  "input_tokens", "cached_input_tokens", "cache_write_tokens", "output_tokens", "reasoning_tokens",
                  "total_tokens", "images", "api_cost_usd", "list_price_value_usd", "cache_savings_usd",
                  "batch_savings_usd", "price_snapshot_date", "price_backfilled"]
    print("Writing data/ ...")
    write_csv(os.path.join(out_dir, "fact_ai_usage_daily.csv"), usage_cols, usage)

    # ---- fact: active users monthly (user- and seat-driven use cases, workday average)
    ucs = {u["use_case_id"]: u for u in use_cases}
    acc = collections.defaultdict(list)
    for (ucid, dept, day), (_req, users) in volumes.items():
        if users is not None and cal.is_workday(day):
            acc[(month_start(day), dept, ucid)].append(users)
    users_rows = [{"month": m, "department": dept, "use_case_id": ucid, "use_case": ucs[ucid]["use_case"],
                   "avg_workday_active_users": round(sum(v) / len(v), 1), "workdays": len(v)}
                  for (m, dept, ucid), v in sorted(acc.items())]
    write_csv(os.path.join(out_dir, "fact_ai_users_monthly.csv"),
              ["month", "department", "use_case_id", "use_case", "avg_workday_active_users", "workdays"], users_rows)

    # ---- fact: seats monthly
    seat_cols = ["month", "department", "product_id", "product", "vendor", "headcount", "seats_assigned",
                 "seats_active", "utilization", "price_per_seat_usd", "seat_cost_usd", "is_complete_month", "price_note"]
    write_csv(os.path.join(out_dir, "fact_ai_seats_monthly.csv"), seat_cols, seats.rows)

    # ---- fact: spend monthly (API usage + seat licenses)
    spend = collections.defaultdict(lambda: collections.Counter())
    for r in usage:
        if r["billing_type"] != "Pay-per-token API":
            continue
        k = (month_start(r["date"]), r["department"], r["usage_type"], r["vendor"])
        c = spend[k]
        c["cost_usd"] += r["api_cost_usd"]
        c["requests"] += r["requests"]
        c["total_tokens"] += r["total_tokens"]
    for s in seats.rows:
        if s["month"] > company.end:
            continue
        k = (s["month"], s["department"], "Seat licenses", s["vendor"])
        spend[k]["cost_usd"] += s["seat_cost_usd"]
        spend[k]["seats_assigned"] += s["seats_assigned"]
    complete = lambda m: add_months(m, 1) <= company.end + dt.timedelta(days=1)  # noqa: E731
    spend_rows = []
    by_dept_month = collections.Counter()
    for (m, dept, cat, vendor), c in sorted(spend.items()):
        spend_rows.append({"month": m, "department": dept, "cost_category": cat, "vendor": vendor,
                           "cost_usd": round(c["cost_usd"], 2), "requests": c["requests"] or None,
                           "total_tokens": c["total_tokens"] or None, "seats_assigned": c["seats_assigned"] or None,
                           "is_complete_month": complete(m)})
        by_dept_month[(dept, m)] += c["cost_usd"]
    write_csv(os.path.join(out_dir, "fact_ai_spend_monthly.csv"),
              ["month", "department", "cost_category", "vendor", "cost_usd", "requests", "total_tokens",
               "seats_assigned", "is_complete_month"], spend_rows)

    # ---- fact: budget monthly
    one_off = {u["use_case_id"] for u in use_cases if u["end_date"]}
    projects = collections.Counter()
    for r in usage:
        if r["use_case_id"] in one_off:
            projects[(r["department"], month_start(r["date"]))] += r["api_cost_usd"]
    budget_rows = build_budget(company, by_dept_month, noise, projects)
    write_csv(os.path.join(out_dir, "fact_ai_budget_monthly.csv"),
              ["month", "department", "fiscal_year", "headcount", "budget_usd"], budget_rows)

    # ---- dim: date
    date_rows = []
    for day in daterange(company.months[0], company.budget_end):
        date_rows.append({
            "date": day, "year": day.year, "quarter": f"Q{(day.month - 1) // 3 + 1}",
            "year_quarter": f"{day.year}-Q{(day.month - 1) // 3 + 1}", "month": month_start(day),
            "month_name": day.strftime("%b %Y"), "week_start": day - dt.timedelta(days=day.weekday()),
            "day_of_week": day.strftime("%a"), "day_of_week_num": day.isoweekday(),
            "is_weekend": cal.is_weekend(day), "is_holiday": cal.is_holiday(day),
            "holiday_name": cal.holidays.get(day, ""), "is_workday": cal.is_workday(day),
            "has_actuals": day <= company.end, "is_complete_month": complete(month_start(day)),
        })
    write_csv(os.path.join(out_dir, "dim_date.csv"), list(date_rows[0].keys()), date_rows)

    # ---- dim: department
    dept_rows = []
    for x in company.depts:
        s = soc_avg.get(x["soc_major_group"], {})
        dept_rows.append({
            "department": x["department"], "department_code": x["code"], "division": x["division"],
            "cost_center": x["cost_center"], "headcount_jan_2025": x["headcount_start"],
            "headcount_dec_2026": x["headcount_end"], "soc_major_group": x["soc_major_group"],
            "soc_major_group_name": soc_names.get(x["soc_major_group"], ""),
            "aei_api_usage_share_pct": round(s.get("pct", 0), 2) if s else None,
            "aei_human_only_time_hours": round(s.get("human_only_time_mean", 0), 2) if s else None,
            "aei_human_with_ai_time_minutes": round(s.get("human_with_ai_time_mean", 0), 2) if s else None,
            "aei_automation_pct": round(s.get("collaboration_bucket_automation_pct", 0), 2) if s else None,
        })
    write_csv(os.path.join(out_dir, "dim_department.csv"), list(dept_rows[0].keys()), dept_rows)

    # ---- dim: use case
    uc_rows = []
    for u in use_cases:
        uc_rows.append({
            "use_case_id": u["use_case_id"], "use_case": u["use_case"], "usage_type": u["usage_type"],
            "batch_from": u["batch_from"], "aei_topic": u["aei_topic"],
            "aei_topic_share_pct": round(topic_avg[u["aei_topic"]], 2) if u["aei_topic"] in topic_avg else None,
            "aei_calibrated": u["calibrate"] == "TRUE",
            "aei_volume_factor": round(factors.get(u["aei_topic"], 1.0), 4) if u["calibrate"] == "TRUE" else None,
            "go_live": u["go_live"], "end_date": u["end_date"], "primary_slots": u["slots"],
            "requests_per_task": u["requests_per_task"],
            "assumed_minutes_saved_per_task": u["minutes_saved_per_task"],
            "avg_input_tokens_per_request": u["input_tokens"], "avg_output_tokens_per_request": u["output_tokens"],
            "description": u["description"],
        })
    write_csv(os.path.join(out_dir, "dim_use_case.csv"), list(uc_rows[0].keys()), uc_rows)

    # ---- dim: usage type
    write_csv(os.path.join(out_dir, "dim_usage_type.csv"), ["usage_type", "billing_type", "description", "sort_order"],
              [{"usage_type": u, "billing_type": b, "description": t, "sort_order": i + 1}
               for i, (u, b, t) in enumerate(USAGE_TYPES)])

    # ---- dim: model
    used = collections.defaultdict(lambda: [None, None, 0.0, 0])
    for r in usage:
        u = used[r["model_key"]]
        u[0] = r["date"] if u[0] is None or r["date"] < u[0] else u[0]
        u[1] = r["date"] if u[1] is None or r["date"] > u[1] else u[1]
        u[2] += r["list_price_value_usd"]
        u[3] += r["total_tokens"]
    or_first = {}
    try:
        with open(os.path.join(root, OPENROUTER_DAILY), encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                or_first.setdefault(r["model_permaslug"], r["date"])
    except FileNotFoundError:
        # A fresh clone has no sibling OpenRouter folder: keep the first-seen dates already in data/.
        prev = os.path.join(out_dir, "dim_model.csv")
        if os.path.exists(prev):
            with open(prev, encoding="utf-8-sig") as fh:
                for r in csv.DictReader(fh):
                    if r.get("openrouter_permaslug") and r.get("openrouter_first_seen"):
                        or_first.setdefault(r["openrouter_permaslug"], r["openrouter_first_seen"])
            print("  (OpenRouter daily file not found; openrouter_first_seen kept from the existing dim_model.csv)")
        else:
            print("  (OpenRouter daily file not found; openrouter_first_seen left blank)")
    model_rows = []
    for key, e in roadmap.models.items():
        fsnap, frow = prices.first(key)
        lsnap, lrow = prices.latest(key)
        u = used.get(key)
        model_rows.append({
            "model_key": key, "model_name": e["model_name"], "vendor": e["vendor"],
            "provider_group": lrow["provider_group"], "slot": e["slot"], "slot_label": e["slot_label"],
            "model_tier": e["tier"], "company_adopt_date": e["adopt_date"],
            "first_used": u[0] if u else None, "last_used": u[1] if u else None,
            "openrouter_permaslug": e["openrouter_permaslug"],
            "openrouter_first_seen": or_first.get(e["openrouter_permaslug"], ""),
            "litellm_first_snapshot": fsnap, "reasoning_tokens_per_output_token": e["reasoning_ratio"],
            "latest_price_input_per_1m": lrow["price_input_per_1m"],
            "latest_price_output_per_1m": lrow["price_output_per_1m"],
            "latest_price_cache_read_per_1m": lrow["price_cache_read_per_1m"],
            "latest_price_per_image": lrow["price_per_image"],
            "first_price_input_per_1m": frow["price_input_per_1m"],
            "first_price_output_per_1m": frow["price_output_per_1m"],
            "total_tokens": u[3] if u else 0, "total_list_price_value_usd": round(u[2], 2) if u else 0,
        })
    model_rows.sort(key=lambda r: (r["slot"], r["company_adopt_date"]))
    write_csv(os.path.join(out_dir, "dim_model.csv"), list(model_rows[0].keys()), model_rows)

    # ---- company model prices monthly (subset of the real price table, for convenience)
    cp_rows = []
    for key in roadmap.models:
        for snap, row in prices.series[key]:
            cp_rows.append({"snapshot_date": snap, "model_key": key, "model_name": roadmap.models[key]["model_name"],
                            "vendor": roadmap.models[key]["vendor"], "slot": roadmap.models[key]["slot"],
                            "price_input_per_1m": row["price_input_per_1m"],
                            "price_output_per_1m": row["price_output_per_1m"],
                            "price_blended_3to1_per_1m": row["price_blended_3to1_per_1m"],
                            "price_cache_read_per_1m": row["price_cache_read_per_1m"],
                            "price_cache_write_per_1m": row["price_cache_write_per_1m"],
                            "price_batch_input_per_1m": row["price_batch_input_per_1m"],
                            "price_batch_output_per_1m": row["price_batch_output_per_1m"],
                            "price_per_image": row["price_per_image"]})
    write_csv(os.path.join(out_dir, "company_model_prices_monthly.csv"), list(cp_rows[0].keys()), cp_rows)

    # ---- the model in each slot on the 1st of each month, with its list price (for tier price charts)
    sp_rows = []
    for slot, seq in roadmap.slots.items():
        firsts = [used[e["model_key"]][0] for e in seq if e["model_key"] in used]
        if not firsts:
            continue
        for m in company.months:
            if m < month_start(min(firsts)) or m > company.end:
                continue
            cur = [e for e in seq if e["adopt_date"] <= m]
            if not cur:
                continue
            e = cur[-1]
            snap, pr, _b = prices.at(e["model_key"], m)
            sp_rows.append({"month": m, "slot": slot, "slot_label": e["slot_label"], "vendor": e["vendor"],
                            "model_tier": e["tier"], "model_key": e["model_key"], "model_name": e["model_name"],
                            "price_input_per_1m": pr["price_input_per_1m"], "price_output_per_1m": pr["price_output_per_1m"],
                            "price_blended_3to1_per_1m": pr["price_blended_3to1_per_1m"],
                            "price_cache_read_per_1m": pr["price_cache_read_per_1m"], "price_per_image": pr["price_per_image"],
                            "price_snapshot_date": snap})
    sp_rows.sort(key=lambda r: (r["slot"], r["month"]))
    write_csv(os.path.join(out_dir, "company_slot_prices_monthly.csv"), list(sp_rows[0].keys()), sp_rows)

    # ---- reference: AEI request topics vs company mix
    a_, b_ = AEI_CALIBRATION_WINDOW
    final_topic = collections.Counter()
    uc_topic = {u["use_case_id"]: u["aei_topic"] for u in use_cases if u["calibrate"] == "TRUE" and u["aei_topic"]}
    for (ucid, _dept, day), (req, _u) in volumes.items():
        if ucid in uc_topic and a_ <= day <= b_:
            final_topic[uc_topic[ucid]] += req
    ftot = sum(final_topic.values())
    topic_rows = []
    for t, v in sorted(topic_avg.items(), key=lambda kv: -kv[1]):
        rep = next((x for x in topic_report if x["topic"] == t), None)
        topic_rows.append({
            "aei_topic": t, "aei_share_pct": round(v, 2),
            "mapped_use_cases": ", ".join(sorted(k for k, tt in uc_topic.items() if tt == t)),
            "aei_share_of_mapped_topics_pct": round(rep["aei_share_of_mapped_topics"] * 100, 2) if rep else None,
            "company_share_before_nudge_pct": round(rep["company_share_before_nudge"] * 100, 2) if rep else None,
            "company_share_pct": round(final_topic[t] / ftot * 100, 2) if t in final_topic else None,
            "volume_factor": round(rep["volume_factor"], 4) if rep else None,
        })
    write_csv(os.path.join(out_dir, "ref_aei_request_topics.csv"), list(topic_rows[0].keys()), topic_rows)

    occ_rows = []
    for code, ms in sorted(soc_avg.items(), key=lambda kv: -kv[1].get("pct", 0)):
        occ_rows.append({"soc_major_group": code, "soc_major_group_name": soc_names.get(code, ""),
                         "aei_api_usage_share_pct": round(ms.get("pct", 0), 2),
                         "human_only_time_hours": round(ms.get("human_only_time_mean", 0), 2),
                         "human_with_ai_time_minutes": round(ms.get("human_with_ai_time_mean", 0), 2),
                         "automation_pct": round(ms.get("collaboration_bucket_automation_pct", 0), 2),
                         "augmentation_pct": round(ms.get("collaboration_bucket_augmentation_pct", 0), 2),
                         "ai_autonomy_mean_1to5": round(ms.get("ai_autonomy_mean", 0), 2),
                         "company_departments": ", ".join(x["department"] for x in company.depts
                                                          if x["soc_major_group"] == code)})
    write_csv(os.path.join(out_dir, "ref_aei_occupations.csv"), list(occ_rows[0].keys()), occ_rows)

    # ---- reference: vendor share, OpenRouter market (real) vs company (mock)
    vs = collections.defaultdict(collections.Counter)
    try:
        with open(os.path.join(root, OPENROUTER_DAILY), encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                vendor = r["author_name"] if r["is_other_row"] != "TRUE" else "Other"
                vs[("OpenRouter market (real)", r["date"][:7] + "-01")][vendor] += int(r["total_tokens"] or 0)
    except FileNotFoundError:
        # No OpenRouter file next to the repo: carry over the market rows already in data/.
        prev = os.path.join(out_dir, "ref_market_vendor_share_monthly.csv")
        if os.path.exists(prev):
            with open(prev, encoding="utf-8-sig") as fh:
                for r in csv.DictReader(fh):
                    if r["source"].startswith("OpenRouter"):
                        vs[(r["source"], r["month"])][r["vendor"]] += int(r["tokens"])
    for r in usage:
        vs[(f"{cfg['company_name']} (mock)", month_start(r["date"]).isoformat())][r["vendor"]] += r["total_tokens"]
    keep = {"Anthropic", "OpenAI", "Google", "Microsoft", "Meta", "DeepSeek", "Qwen", "xAI", "Mistral", "Z.ai",
            "MoonshotAI", "MiniMax", "Tencent", "Xiaomi"}
    vs_rows = []
    for (source, m), c in sorted(vs.items()):
        tot = sum(c.values())
        folded = collections.Counter()
        for v, n in c.items():
            folded[v if v in keep else "Other"] += n
        for v, n in sorted(folded.items(), key=lambda kv: -kv[1]):
            vs_rows.append({"month": m, "source": source, "vendor": v, "tokens": n, "share": round(n / tot, 6)})
    write_csv(os.path.join(out_dir, "ref_market_vendor_share_monthly.csv"),
              ["month", "source", "vendor", "tokens", "share"], vs_rows)

    # ---- events (for annotations)
    ev = []
    def price_label(key, day):
        _s, pr, _b = prices.at(key, day)
        if pr["price_per_image"] is not None and not pr["price_output_per_1m"]:
            return f"${pr['price_per_image']:g} per image"
        return f"${pr['price_input_per_1m'] or 0:g} in / ${pr['price_output_per_1m'] or 0:g} out per 1M"

    for slot, seq in roadmap.slots.items():
        for i, e in enumerate(seq):
            if i == 0:
                continue
            prev = seq[i - 1]
            u, pu = used.get(e["model_key"]), used.get(prev["model_key"])
            if not u or not pu or pu[1] < e["adopt_date"]:
                continue  # only migrations the company actually made
            ev.append({"event_date": e["adopt_date"], "event_type": "Model migration", "is_real_world": False,
                       "title": f"{e['slot_label']}: {prev['model_name']} to {e['model_name']}",
                       "description": f"{prev['model_name']} ({price_label(prev['model_key'], e['adopt_date'])}) to "
                                      f"{e['model_name']} ({price_label(e['model_key'], e['adopt_date'])}). Traffic moves "
                                      f"over {cfg['model_migration_ramp_days']} days.", "model_key": e["model_key"]})
    with open(os.path.join(out_dir, "real_model_price_changes.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            u = used.get(r["litellm_key"])
            if not u or r["change_type"] not in ("price cut", "price increase", "mixed change"):
                continue
            snap = d(r["snapshot_date"])
            if not (u[0] <= snap and d(r["prev_snapshot_date"]) < u[1]):
                continue  # the change must land while the company was still using the model
            if roadmap.models[r["litellm_key"]]["tier"] == "Image" and r["old_price_per_image"] == r["new_price_per_image"]:
                continue  # per-image models: only the per-image price reaches the bill

            def money(v):
                return f"${float(v):g}"
            moved = []
            for part, a_, b_ in (("input", r["old_input_per_1m"], r["new_input_per_1m"]),
                                 ("output", r["old_output_per_1m"], r["new_output_per_1m"]),
                                 ("cache read", r["old_cache_read_per_1m"], r["new_cache_read_per_1m"]),
                                 ("per image", r["old_price_per_image"], r["new_price_per_image"])):
                if a_ and b_ and abs(float(a_) - float(b_)) > 1e-12:
                    moved.append(f"{part} {money(a_)} to {money(b_)}")
            if not moved:
                continue
            text = ", ".join(moved)
            unit = "" if moved == [m for m in moved if m.startswith("per image")] else " per 1M tokens"
            same = [p for p in ("input", "output") if not any(m.startswith(p) for m in moved)]
            ev.append({"event_date": snap, "event_type": "List price change (real)", "is_real_world": True,
                       "title": f"{roadmap.models[r['litellm_key']]['model_name']} {r['change_type']}",
                       "description": f"{text[0].upper() + text[1:]}{unit}"
                                      f"{'; ' + ' and '.join(same) + ' unchanged' if same and unit else ''}. "
                                      f"Seen in the LiteLLM price file between {r['prev_snapshot_date']} and {r['snapshot_date']}.",
                       "model_key": r["litellm_key"]})
    for u in use_cases:
        ev.append({"event_date": d(u["go_live"]), "event_type": "Use case launch", "is_real_world": False,
                   "title": f"Launched {u['use_case']}", "description": u["description"], "use_case_id": u["use_case_id"]})
        if u["batch_from"] and u["batch_from"] != u["go_live"]:
            ev.append({"event_date": d(u["batch_from"]), "event_type": "Cost optimization", "is_real_world": False,
                       "title": f"{u['use_case']} moved to the batch API",
                       "description": "Requests now go through the provider's batch API at its batch price.",
                       "use_case_id": u["use_case_id"]})
        if u["slots_change_date"]:
            ev.append({"event_date": d(u["slots_change_date"]), "event_type": "Model mix change", "is_real_world": False,
                       "title": f"{u['use_case']}: model mix changed",
                       "description": f"From {u['slots']} to {u['slots_after_change']}.", "use_case_id": u["use_case_id"]})
        if u["pilot_until"]:
            ev.append({"event_date": d(u["pilot_until"]), "event_type": "Rollout", "is_real_world": False,
                       "title": f"{u['use_case']} rolled out beyond the pilot",
                       "description": "Adoption ramps from the pilot group to all eligible employees.",
                       "use_case_id": u["use_case_id"]})
    ev.append({"event_date": d(cfg["caching_rollout_date"]), "event_type": "Cost optimization", "is_real_world": False,
               "title": "Prompt caching rolled out",
               "description": "Shared system prompts and context are cached in the internal apps, so most repeated "
                              "input tokens are billed at the cache-read price."})
    ev.append({"event_date": d(cfg["model_routing_date"]), "event_type": "Cost optimization", "is_real_world": False,
               "title": "Model routing turned on",
               "description": "Simple requests in code review, support drafting, knowledge search, the IT agent and "
                              "translation go to small models first."})
    for x in cfg["incidents"]:
        ev.append({"event_date": d(x["start"]), "end_date": d(x["end"]), "event_type": x.get("type", "Incident"),
                   "is_real_world": False, "title": x["title"], "description": x["description"],
                   "use_case_id": x["use_case_id"]})
    for x in cfg["campaigns"]:
        ev.append({"event_date": d(x["start"]), "end_date": d(x["end"]), "event_type": "Campaign", "is_real_world": False,
                   "title": x["title"], "description": "Marketing volume runs higher during the campaign.",
                   "department": "Marketing"})
    for p in cfg["seat_products"]:
        for i, ph in enumerate(p["phases"]):
            ev.append({"event_date": d(ph["from"]), "event_type": "Seat licenses", "is_real_world": False,
                       "title": f"{p['product']}: {'contract start' if i == 0 else 'seat change'}",
                       "description": "Coverage by department: " + ", ".join(f"{k if k != '*' else 'all'} {v:.0%}"
                                                                             for k, v in ph["coverage"].items())})
        if p.get("true_up_date"):
            ev.append({"event_date": d(p["true_up_date"]), "event_type": "Seat licenses", "is_real_world": False,
                       "title": f"{p['product']}: seat true-up",
                       "description": "Seats unused for 60 days were reclaimed at renewal."})
    ev = [e for e in ev if e["event_date"] <= company.end]
    ev.sort(key=lambda e: (e["event_date"], e["event_type"]))
    write_csv(os.path.join(out_dir, "ai_events.csv"),
              ["event_date", "end_date", "event_type", "is_real_world", "title", "description", "department",
               "use_case_id", "model_key"], ev)

    # ---- summary
    tot_api = sum(r["api_cost_usd"] for r in usage)
    tot_seat = sum(s["seat_cost_usd"] for s in seats.rows if s["month"] <= company.end)
    by_year = collections.Counter()
    for (dept, m), v in by_dept_month.items():
        by_year[m.year] += v
    summary = {
        "company": cfg["company_name"], "data_through": company.end.isoformat(),
        "usage_rows": len(usage), "api_cost_usd": round(tot_api, 2), "seat_cost_usd": round(tot_seat, 2),
        "total_cost_by_year": {str(k): round(v, 2) for k, v in sorted(by_year.items())},
        "aei_volume_factors": {k: round(v, 4) for k, v in factors.items()},
        "backfilled_price_rows": sum(1 for r in usage if r["price_backfilled"]),
    }
    with open(os.path.join(out_dir, "_build_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
