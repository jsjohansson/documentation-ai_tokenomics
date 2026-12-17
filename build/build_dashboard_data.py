"""Aggregate the POC CSVs into dashboards/assets/data.js for the HTML mock-up.

Run from the POC folder after build_mock_company.py:
    python -I build\\build_dashboard_data.py --root .
"""
import argparse
import collections
import csv
import datetime as dt
import json
import os


def rows(root, name):
    with open(os.path.join(root, "data", name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def f(v):
    try:
        return float(v) if v not in ("", None) else 0.0
    except ValueError:
        return 0.0


CAT_FOLD = {
    "Coding agent": "Coding agent",
    "Seat licenses": "Seat licenses",
    "Internal app": "Internal apps",
    "Agent workflow": "Agents, batch and other",
    "Batch job": "Agents, batch and other",
    "Embeddings": "Agents, batch and other",
    "Image generation": "Agents, batch and other",
}
CATS = ["Coding agent", "Seat licenses", "Internal apps", "Agents, batch and other"]
VENDORS = ["Anthropic", "OpenAI", "Google", "Microsoft"]
KEY_EVENT_TYPES = {"Rollout", "Cost optimization", "Incident", "Seat licenses"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    root = a.root
    with open(os.path.join(root, "data", "_build_summary.json"), encoding="utf-8") as fh:
        summary = json.load(fh)
    with open(os.path.join(root, "config", "company.json"), encoding="utf-8") as fh:
        company = json.load(fh)
    end = dt.date.fromisoformat(summary["data_through"])

    spend = rows(root, "fact_ai_spend_monthly.csv")
    budget = rows(root, "fact_ai_budget_monthly.csv")
    usage = rows(root, "fact_ai_usage_daily.csv")
    seats = rows(root, "fact_ai_seats_monthly.csv")
    events = rows(root, "ai_events.csv")
    models = rows(root, "dim_model.csv")
    cprices = rows(root, "company_model_prices_monthly.csv")
    topics = rows(root, "ref_aei_request_topics.csv")
    vshare = rows(root, "ref_market_vendor_share_monthly.csv")
    ucs = {r["use_case_id"]: r for r in rows(root, "dim_use_case.csv")}
    depts = rows(root, "dim_department.csv")

    months = sorted({r["month"] for r in budget})
    mi = {m: i for i, m in enumerate(months)}
    n = len(months)
    def month_end(m):
        d0 = dt.date.fromisoformat(m)
        nxt = dt.date(d0.year + d0.month // 12, d0.month % 12 + 1, 1)
        return nxt - dt.timedelta(days=1)

    complete = [month_end(m) <= end for m in months]
    last_full = max(i for i, c in enumerate(complete) if c and months[i] <= end.isoformat())

    # ---- spend by folded category, by department, by vendor
    cat = {c: [0.0] * n for c in CATS}
    dept_month = collections.defaultdict(lambda: [0.0] * n)
    dept_seat = collections.defaultdict(lambda: [0.0] * n)
    dept_cat = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0] * n))
    for r in spend:
        i = mi[r["month"]]
        v = f(r["cost_usd"])
        cat[CAT_FOLD[r["cost_category"]]][i] += v
        dept_month[r["department"]][i] += v
        dept_cat[r["department"]][CAT_FOLD[r["cost_category"]]][i] += v
        if r["cost_category"] == "Seat licenses":
            dept_seat[r["department"]][i] += v
    bud_total = [0.0] * n
    bud_dept = collections.defaultdict(lambda: [0.0] * n)
    head = collections.defaultdict(lambda: [0] * n)
    for r in budget:
        i = mi[r["month"]]
        bud_total[i] += f(r["budget_usd"])
        bud_dept[r["department"]][i] = f(r["budget_usd"])
        head[r["department"]][i] = int(r["headcount"])
    total = [sum(cat[c][i] for c in CATS) for i in range(n)]
    hc_total = [sum(head[d["department"]][i] for d in depts) for i in range(n)]

    # ---- department drill-down accumulators
    def slug(s):
        out = "".join(ch.lower() if ch.isalnum() else "-" for ch in s)
        while "--" in out:
            out = out.replace("--", "-")
        return out.strip("-")

    dd = {d["department"]: {
        "uc": collections.defaultdict(collections.Counter), "uc_all": set(),
        "model": collections.defaultdict(collections.Counter), "model_vendor": {},
        "vendor26": collections.Counter(), "vendor25": collections.Counter(), "sav": collections.Counter(),
        "api_m": [0.0] * n, "tok_m": [0.0] * n, "users": {},
        "seats": collections.defaultdict(lambda: {"assigned": [0] * n, "active": [0] * n}),
    } for d in depts}
    for r in spend:
        if r["month"].startswith("2026"):
            dd[r["department"]]["vendor26"][r["vendor"]] += f(r["cost_usd"])
        elif r["month"].startswith("2025"):
            dd[r["department"]]["vendor25"][r["vendor"]] += f(r["cost_usd"])

    # ---- usage-derived monthly series
    tok = [0.0] * n
    val = [0.0] * n
    api = [0.0] * n
    inp = [0.0] * n
    cached = [0.0] * n
    cache_sav = [0.0] * n
    batch_sav = [0.0] * n
    daily = collections.Counter()
    uc_cost = collections.Counter()
    uc_req = collections.Counter()
    uc_tok = collections.Counter()
    uc_val = collections.Counter()
    uc_sav = collections.Counter()
    uc_dept = collections.defaultdict(collections.Counter)
    vendor_tok = collections.defaultdict(collections.Counter)
    tier_tok = collections.defaultdict(lambda: [0.0] * n)
    seat_val = [0.0] * n
    dept_top_uc = collections.defaultdict(collections.Counter)
    for r in usage:
        i = mi[r["date"][:7] + "-01"]
        t = f(r["total_tokens"])
        tok[i] += t
        val[i] += f(r["list_price_value_usd"])
        api[i] += f(r["api_cost_usd"])
        if r["billing_type"] == "Pay-per-token API":
            inp[i] += f(r["input_tokens"])
            cached[i] += f(r["cached_input_tokens"])
        cache_sav[i] += f(r["cache_savings_usd"])
        batch_sav[i] += f(r["batch_savings_usd"])
        daily[r["date"]] += f(r["api_cost_usd"])
        vendor_tok[r["date"][:7] + "-01"][r["vendor"]] += t
        tier_tok[r["model_tier"]][i] += t
        if r["billing_type"] != "Pay-per-token API":
            seat_val[i] += f(r["list_price_value_usd"])
        x = dd[r["department"]]
        x["api_m"][i] += f(r["api_cost_usd"])
        x["tok_m"][i] += t
        x["uc_all"].add(r["use_case_id"])
        if r["date"] >= "2026-01-01":
            cu = x["uc"][r["use_case_id"]]
            cu["value"] += f(r["list_price_value_usd"])
            cu["cost"] += f(r["api_cost_usd"])
            cu["requests"] += f(r["requests"])
            cu["tokens"] += t
            cm = x["model"][r["model_name"]]
            cm["value"] += f(r["list_price_value_usd"])
            cm["tokens"] += t
            x["model_vendor"][r["model_name"]] = r["vendor"]
            x["sav"]["cache"] += f(r["cache_savings_usd"])
            x["sav"]["batch"] += f(r["batch_savings_usd"])
            u = r["use_case_id"]
            uc_cost[u] += f(r["api_cost_usd"])
            uc_val[u] += f(r["list_price_value_usd"])
            uc_req[u] += f(r["requests"])
            uc_tok[u] += t
            uc_sav[u] += f(r["cache_savings_usd"]) + f(r["batch_savings_usd"])
            uc_dept[u][r["department"]] += f(r["list_price_value_usd"])
            dept_top_uc[r["department"]][u] += f(r["list_price_value_usd"])

    # ---- seats by product
    seat = collections.defaultdict(lambda: {"assigned": [0] * n, "active": [0] * n, "cost": [0.0] * n})
    prod_name = {}
    for r in seats:
        i = mi[r["month"]]
        s = seat[r["product_id"]]
        s["assigned"][i] += int(r["seats_assigned"])
        s["active"][i] += int(r["seats_active"])
        s["cost"][i] += f(r["seat_cost_usd"])
        prod_name[r["product_id"]] = r["product"]
        ds = dd[r["department"]]["seats"][r["product_id"]]
        ds["assigned"][i] += int(r["seats_assigned"])
        ds["active"][i] += int(r["seats_active"])
    for r in rows(root, "fact_ai_users_monthly.csv"):
        if r["month"] == months[last_full]:
            dd[r["department"]]["users"][r["use_case_id"]] = f(r["avg_workday_active_users"])

    # ---- model roadmap ("metro") and the price each slot paid over time
    by_slot = collections.defaultdict(list)
    for m in models:
        by_slot[m["slot"]].append(m)
    price_at = collections.defaultdict(list)
    for r in cprices:
        price_at[r["model_key"]].append((r["snapshot_date"], r))
    for k in price_at:
        price_at[k].sort()

    def price(key, day):
        best = None
        for s, r in price_at[key]:
            if s <= day:
                best = r
        return best or price_at[key][0][1]

    slot_order = ["anthropic_opus", "anthropic_sonnet", "anthropic_haiku", "openai_frontier", "openai_workhorse",
                  "openai_small", "google_pro", "google_flash", "google_lite", "microsoft_reasoning", "microsoft_cyber",
                  "microsoft_small", "embedding", "image"]
    metro = []
    for slot in slot_order:
        seq = sorted((m for m in by_slot.get(slot, []) if m["first_used"]), key=lambda m: m["company_adopt_date"])
        if not seq:
            continue
        stations = []
        for m in seq:
            start = max(m["company_adopt_date"], m["first_used"]) if m["company_adopt_date"] else m["first_used"]
            p = price(m["model_key"], start)
            stations.append({"date": m["first_used"] if m["first_used"] > m["company_adopt_date"] else m["company_adopt_date"],
                             "last": m["last_used"], "model": m["model_name"],
                             "in": f(p["price_input_per_1m"]), "out": f(p["price_output_per_1m"]),
                             "img": f(p["price_per_image"]) if p["price_per_image"] else None})
        metro.append({"slot": slot, "label": seq[0]["slot_label"], "vendor": seq[0]["vendor"],
                      "tier": seq[0]["model_tier"], "stations": stations})

    # tier price lines: blended 3:1 list price of the model in use on the 1st of each month
    tiers = collections.defaultdict(dict)
    vendor_of_slot = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "microsoft": "Microsoft"}
    for slot in slot_order:
        pre = slot.split("_")[0]
        if pre not in vendor_of_slot:
            continue
        seq = sorted((m for m in by_slot.get(slot, [])), key=lambda m: m["company_adopt_date"])
        used = [m["first_used"] for m in seq if m["first_used"]]
        if not used:
            continue
        slot_start = min(used)[:7] + "-01"
        line = []
        for m_ in months:
            if m_ > end.isoformat() or m_ < slot_start:
                line.append(None)
                continue
            cur = [m for m in seq if m["company_adopt_date"] <= m_]
            if not cur:
                line.append(None)
                continue
            m = cur[-1]
            p = price(m["model_key"], m_)
            line.append({"v": round(f(p["price_blended_3to1_per_1m"]), 4), "model": m["model_name"],
                         "in": f(p["price_input_per_1m"]), "out": f(p["price_output_per_1m"])})
        tiers[vendor_of_slot[pre]][seq[0]["model_tier"]] = line

    # ---- vendor share, company vs market, last complete month
    lm = months[last_full]
    comp = vendor_tok[lm]
    ctot = sum(comp.values())
    market = collections.Counter()
    for r in vshare:
        if r["month"] == lm and r["source"].startswith("OpenRouter"):
            market[r["vendor"]] += f(r["tokens"])
    mtot = sum(market.values())

    def shares(counter, tot):
        out = [{"name": v, "share": counter.get(v, 0) / tot} for v in VENDORS]
        out.append({"name": "Other", "share": max(0.0, 1 - sum(x["share"] for x in out))})
        return out

    # ---- departments table
    year = "2026"
    ytd_idx = [i for i, m in enumerate(months) if m.startswith(year) and months[i] <= end.isoformat()]
    full_idx = [i for i in ytd_idx if complete[i]]
    dept_rows = []
    for d in depts:
        name = d["department"]
        s26 = sum(dept_month[name][i] for i in full_idx)
        b26 = sum(bud_dept[name][i] for i in full_idx)
        s25 = sum(dept_month[name][i] for i, m in enumerate(months) if m.startswith("2025"))
        b25 = sum(bud_dept[name][i] for i, m in enumerate(months) if m.startswith("2025"))
        top = dept_top_uc[name].most_common(1)
        dept_rows.append({
            "name": name, "division": d["division"], "head": head[name][last_full],
            "spend26": round(s26), "budget26": round(b26), "spend25": round(s25), "budget25": round(b25),
            "seats26": round(sum(dept_seat[name][i] for i in full_idx)),
            "per_head": [round(dept_month[name][i] / head[name][i], 2) if head[name][i] and i <= last_full else None
                         for i in range(n)],
            "budget_per_head": [round(bud_dept[name][i] / head[name][i], 2) if head[name][i] else None for i in range(n)],
            "top_use_case": ucs[top[0][0]]["use_case"] if top else "",
            "cats26": {c: round(sum(dept_cat[name][c][i] for i in full_idx)) for c in CATS},
            "soc": d["soc_major_group_name"],
        })
    for r in dept_rows:
        r["api26"] = r["spend26"] - r["seats26"]
    dept_rows.sort(key=lambda r: -r["spend26"])

    # ---- use cases (2026 to date)
    uc_rows = []
    for u, v in uc_val.most_common():
        top_d = uc_dept[u].most_common(1)[0][0]
        uc_rows.append({"id": u, "name": ucs[u]["use_case"], "type": ucs[u]["usage_type"], "cost": round(uc_cost[u]),
                        "value": round(v), "requests": round(uc_req[u]), "tokens": round(uc_tok[u]),
                        "per_1k": round(v / uc_req[u] * 1000, 2) if uc_req[u] else None,
                        "savings": round(uc_sav[u]), "dept": top_d, "billing": "seat" if ucs[u]["usage_type"] == "Chat assistant" else "api"})

    # ---- events: key company events for the overview, and real price changes
    key_events = [e for e in events if e["event_type"] in KEY_EVENT_TYPES and
                  not (e["event_type"] == "Seat licenses" and "contract start" in e["title"] and "IDE" in e["title"])]
    price_events = [e for e in events if e["event_type"] == "List price change (real)"]
    migr = [e for e in events if e["event_type"] == "Model migration"]

    def ev(e):
        return {"date": e["event_date"], "end": e["end_date"], "type": e["event_type"], "title": e["title"],
                "text": e["description"], "real": e["is_real_world"] == "TRUE"}

    # ---- department drill-down detail
    dept_detail = {}
    for d in depts:
        name = d["department"]
        x = dd[name]
        ucl = []
        for u, c in x["uc"].items():
            users = x["users"].get(u)
            ucl.append({"id": u, "name": ucs[u]["use_case"], "type": ucs[u]["usage_type"],
                        "billing": "seat" if ucs[u]["usage_type"] == "Chat assistant" else "api",
                        "value": round(c["value"], 2), "cost": round(c["cost"], 2), "requests": round(c["requests"]),
                        "tokens": round(c["tokens"]), "per_1k": round(c["value"] / c["requests"] * 1000, 2) if c["requests"] else None,
                        "users": round(users) if users is not None else None})
        ucl.sort(key=lambda r: -r["value"])
        mdl = [{"model": k, "vendor": x["model_vendor"][k], "value": round(c["value"], 2), "tokens": round(c["tokens"])}
               for k, c in x["model"].items()]
        mdl.sort(key=lambda r: -r["value"])

        def relevant(e):
            if e["event_type"] in ("Model migration", "List price change (real)"):
                return False
            if e["department"] == name or (e["use_case_id"] and e["use_case_id"] in x["uc_all"]):
                return True
            if e["event_type"] == "Seat licenses":
                return "true-up" in e["title"] or name in e["description"] or "department: all" in e["description"]
            return e["event_type"] == "Cost optimization" and not e["use_case_id"]

        dept_detail[name] = {
            "slug": slug(name), "division": d["division"], "cost_center": d["cost_center"], "soc": d["soc_major_group_name"],
            "cat": {c: [round(v, 2) for v in dept_cat[name][c]] for c in CATS},
            "budget": [round(v, 2) for v in bud_dept[name]], "head": head[name],
            "api": [round(v, 2) for v in x["api_m"]], "tokens": [round(v) for v in x["tok_m"]],
            "vendor26": {v: round(c) for v, c in x["vendor26"].items()},
            "vendor25": {v: round(c) for v, c in x["vendor25"].items()},
            "use_cases": ucl, "models": mdl[:12],
            "seats": {pid: {"name": prod_name[pid], **v} for pid, v in sorted(x["seats"].items())},
            "savings26": {k: round(v) for k, v in x["sav"].items()},
            "events": [ev(e) for e in sorted(events, key=lambda e: e["event_date"]) if relevant(e)],
        }

    # ---- KPIs
    def ysum(series, yr, only_complete=False):
        return sum(series[i] for i, m in enumerate(months) if m.startswith(yr) and m <= end.isoformat()
                   and (complete[i] or not only_complete))

    lm_num = int(months[last_full][5:7])
    data = {
        "meta": {"company": company["company_name"], "blurb": company["company_blurb"], "through": end.isoformat(),
                 "last_full_month": months[last_full], "generated": dt.date.today().isoformat()},
        "months": months, "complete": complete, "last_full": last_full,
        "cats": CATS, "cat": {c: [round(x, 2) for x in v] for c, v in cat.items()},
        "total": [round(x, 2) for x in total], "budget": [round(x, 2) for x in bud_total],
        "headcount": hc_total,
        "tokens": [round(x) for x in tok], "value": [round(x, 2) for x in val], "api": [round(x, 2) for x in api],
        "input": [round(x) for x in inp], "cached": [round(x) for x in cached],
        "cache_savings": [round(x, 2) for x in cache_sav], "batch_savings": [round(x, 2) for x in batch_sav],
        "tier_tokens": {k: [round(x) for x in v] for k, v in tier_tok.items()},
        "seat_value": [round(x, 2) for x in seat_val],
        "daily": sorted([[d_, round(v, 2)] for d_, v in daily.items()]),
        "seats": {pid: {"name": prod_name[pid], **v} for pid, v in seat.items()},
        "depts": dept_rows,
        "dept_detail": dept_detail,
        "use_cases": uc_rows,
        "topics": [{"topic": t["aei_topic"], "aei": f(t["aei_share_of_mapped_topics_pct"]),
                    "aei_all": f(t["aei_share_pct"]), "company": f(t["company_share_pct"]),
                    "use_cases": t["mapped_use_cases"]} for t in topics if t["mapped_use_cases"]],
        "vendor_share": {"month": lm, "company": shares(comp, ctot), "market": shares(market, mtot)},
        "metro": metro, "tiers": tiers,
        "events": [ev(e) for e in key_events], "price_events": [ev(e) for e in price_events],
        "migrations": [ev(e) for e in migr],
        "sums": {
            "y2025": round(ysum(total, "2025")), "y2026": round(ysum(total, "2026")),
            "y2026_full": round(ysum(total, "2026", True)), "b2026_full": round(ysum(bud_total, "2026", True)),
            "y2025_same_months": round(sum(total[i] for i, m in enumerate(months)
                                           if m.startswith("2025") and int(m[5:7]) <= lm_num)),
            "api2026": round(ysum(api, "2026")), "cache_sav2026": round(ysum(cache_sav, "2026")),
            "batch_sav2026": round(ysum(batch_sav, "2026")),
            "coding2026": round(ysum(cat["Coding agent"], "2026")), "seats2026": round(ysum(cat["Seat licenses"], "2026")),
        },
    }
    out = os.path.join(root, "dashboards", "assets", "data.js")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("// Generated by build/build_dashboard_data.py. Mock company data; model prices are real (LiteLLM).\n")
        fh.write("window.AIPOC = ")
        json.dump(data, fh, separators=(",", ":"))
        fh.write(";\n")
    print(f"wrote {out} ({os.path.getsize(out) / 1024:.0f} KB); last full month {months[last_full]}")


if __name__ == "__main__":
    main()
