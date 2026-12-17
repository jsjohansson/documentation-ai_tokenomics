"""Write the Tableau tables behind the Department details, Models & prices and Usage & efficiency dashboards.

Everything comes from dashboards/assets/data.js (built by build_dashboard_data.py), so the Tableau pages show
exactly the numbers the HTML mock-up shows. KPI text is formatted here with the same rules as the HTML.

Run from the POC folder after build_dashboard_data.py:
    python -I build\\build_tableau_pages.py --root .
"""
import argparse
import csv
import json
import os

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MINUS = "−"


def nf(v, d=0):
    return f"{v:,.{d}f}"


def money(v):
    if v is None:
        return "–"
    a, s = abs(v), MINUS if v < 0 else ""
    if a >= 1e6:
        return s + "$" + nf(a / 1e6, 1 if a >= 1e7 else 2) + "M"
    if a >= 1e4:
        return s + "$" + nf(a / 1e3) + "K"
    if a >= 1e3:
        return s + "$" + nf(a / 1e3, 1) + "K"
    if a >= 100:
        return s + "$" + nf(a)
    if a >= 1:
        return s + "$" + nf(a, 2)
    return "$0" if a == 0 else s + "$" + nf(a, 2 if a >= 0.1 else 3)


def tokens(v):
    a = abs(v)
    if a >= 1e12:
        return nf(v / 1e12, 2) + "T"
    if a >= 1e9:
        return nf(v / 1e9, 0 if a >= 1e11 else 1) + "B"
    if a >= 1e6:
        return nf(v / 1e6, 0 if a >= 1e8 else 1) + "M"
    if a >= 1e3:
        return nf(v / 1e3, 1) + "K"
    return nf(v)


def pct(v, d=0):
    return "–" if v is None else nf(v * 100, d) + "%"


def spct(v, d=0):
    return "–" if v is None else ("+" if v > 0 else MINUS if v < 0 else "") + nf(abs(v) * 100, d) + "%"


def mlab(m, short=False):
    return MON[int(m[5:7]) - 1] + (" ’" + m[2:4] if short else " " + m[:4])


def delta(v, good_when_down, text):
    """Arrow text plus a tone: bad, good or neutral, as the HTML's AI.delta()."""
    up = v > 0
    tone = "bad" if (up and good_when_down) or (not up and good_when_down is False) else ("neutral" if good_when_down is None else "good")
    return ("▲ " if up else "▼ ") + spct(v, 1 if abs(v) < 0.1 else 0).lstrip("+" + MINUS), text, tone


def AI_strip(m):
    """Model name without the vendor brand, as the HTML's stripVendor()."""
    for pre in ("Claude ", "Gemini "):
        if m.startswith(pre):
            m = m[len(pre):]
    return m.replace(" (Bedrock)", "")


def write(root, name, cols, rows):
    with open(os.path.join(root, "data", name), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        w.writerows(rows)
    print(f"wrote data/{name}: {len(rows)} rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = ap.parse_args().root
    s = open(os.path.join(root, "dashboards", "assets", "data.js"), encoding="utf-8").read()
    D = json.loads(s[s.index("{"):s.rindex("}") + 1])
    M, lf = D["months"], D["last_full"]
    prev = lf - 12
    i26 = [i for i, m in enumerate(M) if m.startswith("2026") and i <= lf]
    i25 = [i for i, m in enumerate(M) if m.startswith("2025") and i <= lf]
    cats = D["cats"]
    S = D["sums"]
    kpis = []   # page, department, order, label, value, delta_arrow, delta_text, tone

    def kpi(page, dept, label, value, arrow="", text="", tone="neutral"):
        kpis.append([page, dept, sum(1 for k in kpis if k[0] == page and k[1] == dept) + 1, label, value, arrow, text, tone])

    # ---------------- department detail
    company_ph = [D["total"][i] / D["headcount"][i] if D["headcount"][i] else None for i in range(len(M))]
    breakdown, seats, events = [], [], []
    BS = {}   # (department, year) -> (budget, spend) for the cost-center / vendor tooltips
    for d in D["depts"]:
        name = d["name"]
        x = D["dept_detail"][name]
        total = [sum(x["cat"][c][i] for c in cats) for i in range(len(M))]
        s26, s25 = sum(total[i] for i in i26), sum(total[i] for i in i25)
        b26 = sum(x["budget"][i] for i in i26)
        v = s26 / b26 - 1
        ph = total[lf] / x["head"][lf]
        act = sum(p["active"][lf] for p in x["seats"].values())
        asg = sum(p["assigned"][lf] for p in x["seats"].values())
        sav = (x["savings26"].get("cache") or 0) + (x["savings26"].get("batch") or 0)
        kpi("Department", name, "Spend, 2026", money(s26), *delta(s26 / s25 - 1, None, "on 2025"))
        kpi("Department", name, "Against Budget, 2026", spct(v, 1), ("▲ " if v > 0 else "▼ ") + money(abs(s26 - b26)),
            "over plan" if v > 0 else "under plan", "bad" if v > 0 else "good")
        kpi("Department", name, f"Per Employee, {mlab(M[lf])}", "$" + nf(ph) + "/mo", "", f"company ${nf(company_ph[lf])}/mo")
        kpi("Department", name, f"Seats in Use, {mlab(M[lf])}", pct(act / asg) if asg else "–", "", f"{nf(act)} of {nf(asg)} seats")
        kpi("Department", name, "Caching and Batch Savings, 2026", money(sav), "", "list-price cost avoided")
        b25 = sum(x["budget"][i] for i in i25)
        BS[(name, 2026)] = (round(b26, 2), round(s26, 2))
        BS[(name, 2025)] = (round(b25, 2), round(s25, 2))
        c26 = {c: sum(x["cat"][c][i] for i in i26) for c in cats}
        c25 = {c: sum(x["cat"][c][i] for i in i25) for c in cats}
        for k, c in enumerate(cats):
            breakdown.append([name, "Cost category", c, "", "", c26[c], "", "", "", "", k + 1])
            breakdown.append([name, "Cost category", c, "", "", c25[c], "", "", "", "", k + 1, "", "", "", 2025])
        for k, vend in enumerate(["Anthropic", "OpenAI", "Google", "Microsoft"]):
            breakdown.append([name, "Vendor", vend, "", "", x["vendor26"].get(vend, 0), "", "", "", "", k + 1])
            breakdown.append([name, "Vendor", vend, "", "", x["vendor25"].get(vend, 0), "", "", "", "", k + 1, "", "", "", 2025])
        for k, u in enumerate(x["use_cases"]):
            sub = f"{tokens(u['requests'])} req" + (f" · {nf(u['users'])} people" if u.get("users") is not None else "")
            breakdown.append([name, "Use case", u["name"], u["type"], u["billing"], u["value"], u["requests"], u["tokens"],
                              u["per_1k"], u.get("users", ""), k + 1, "", money(u["value"]), sub])
        for k, m in enumerate(x["models"]):
            breakdown.append([name, "Model", m["model"], m["vendor"], "", m["value"], "", m["tokens"], "", "", k + 1, "",
                              money(m["value"]), tokens(m["tokens"]) + " tokens"])
        for pid, p in x["seats"].items():
            used_txt = f"{nf(p['active'][lf])} of {nf(p['assigned'][lf])} used"
            cp = D["seats"][pid]
            util_txt = f"{pct(cp['active'][lf] / cp['assigned'][lf])} in {mlab(M[lf], True)}" if cp["assigned"][lf] else "–"
            for i, mth in enumerate(M):
                seats.append([mth, name, pid, p["name"].replace("Enterprise chat", "Chat"), p["assigned"][i], p["active"][i], used_txt, util_txt])
        for e in x["events"]:
            events.append([name, e["date"], e["end"], e["type"], e["title"], e["text"].split(". ")[0].rstrip(".") + "."])
    # company use cases (usage page) sit in the same table under department "All departments"
    for k, u in enumerate(D["use_cases"]):
        breakdown.append(["All departments", "Use case", u["name"], f"{u['type']} · mostly {u['dept']}", u["billing"], u["value"],
                          u["requests"], u["tokens"], u["per_1k"], "", k + 1, u["savings"], money(u["value"]),
                          f"{tokens(u['requests'])} req · {money(u['per_1k'])}/1K"])
    for r in breakdown:
        r += [""] * (14 - len(r))
        if len(r) == 14:
            r.append(2026)                     # year: every row in the original set is 2026 data
        elif r[14] == "":
            r[14] = 2026
        r += [""] * (17 - len(r))
        if r[1] in ("Cost category", "Vendor") and (r[0], r[14]) in BS:
            r[15], r[16] = BS[(r[0], r[14])]
    write(root, "prepped_dept_breakdown.csv",
          ["department", "kind", "member", "detail", "billing", "value_usd", "requests", "tokens", "per_1k_requests_usd",
           "active_users_dec", "rank", "savings_usd", "value_text", "sub_text", "year", "year_budget_usd", "year_spend_usd"], breakdown)
    write(root, "prepped_seats_monthly.csv", ["month", "department", "product_id", "product", "seats_paid", "seats_used", "dept_used_text_dec", "company_in_use_text_dec"], seats)
    write(root, "prepped_dept_events.csv", ["department", "event_date", "end_date", "event_type", "title", "what_happened"], events)

    # ---------------- company monthly (models + usage pages)
    tiers = D["tier_tokens"]
    tier_tot = [sum(v[i] for v in tiers.values()) for i in range(len(M))]
    ppm = [D["value"][i] / D["tokens"][i] * 1e6 if D["tokens"][i] > 1e9 else None for i in range(len(M))]
    hit = [D["cached"][i] / D["input"][i] if D["input"][i] > 0 else None for i in range(len(M))]
    rows = []
    for i, mth in enumerate(M):
        rows.append([mth, D["tokens"][i], round(D["value"][i], 2), round(D["api"][i], 2), D["input"][i], D["cached"][i],
                     round(D["cache_savings"][i], 2), round(D["batch_savings"][i], 2), round(D["seat_value"][i], 2),
                     "" if ppm[i] is None else round(ppm[i], 4), "" if hit[i] is None else round(hit[i], 4),
                     tiers.get("Frontier", [0] * 24)[i], tier_tot[i]])
    write(root, "prepped_company_monthly.csv",
          ["month", "total_tokens", "list_price_value_usd", "api_cost_usd", "input_tokens", "cached_input_tokens", "cache_savings_usd",
           "batch_savings_usd", "seat_chat_value_usd", "price_per_1m_usd", "cache_read_share", "frontier_tokens", "all_tier_tokens"], rows)

    # ---------------- models page
    front = lambda i: tiers["Frontier"][i] / tier_tot[i]  # noqa: E731
    kpi("Models", "", "Model Switches Since Jan 2025", nf(len(D["migrations"])), "", f"across {len(D['metro'])} slots")
    kpi("Models", "", "Real List-Price Changes", nf(len(D["price_events"])), "", "on models while in use")
    kpi("Models", "", f"Frontier Models' Share of Tokens, {mlab(M[lf])}", pct(front(lf)), "", f"{pct(front(prev))} in {mlab(M[prev], True)}")
    kpi("Models", "", f"Price per 1M Tokens, {mlab(M[lf])}", money(ppm[lf]), *delta(ppm[lf] / ppm[prev] - 1, True, f"on {mlab(M[prev], True)}"))
    sw = []
    for k, sl in enumerate(D["metro"]):
        for st in sl["stations"]:
            price = (f"${st['in']:g} / ${st['out']:g}" if st.get("in") is not None else (f"${st['img']:g} per image" if st.get("img") else ""))
            sw.append([k + 1, sl["slot"], sl["label"], sl["vendor"], sl["tier"], st["model"], st["date"], st["last"],
                       st.get("in") if st.get("in") is not None else "", st.get("out") if st.get("out") is not None else "",
                       f"{AI_strip(st['model'])} · {price}" if price else AI_strip(st["model"]),
                       AI_strip(st["model"]), price])
    write(root, "prepped_model_switches.csv",
          ["slot_order", "slot", "slot_label", "vendor", "tier", "model", "start_date", "last_date", "input_price_per_1m",
           "output_price_per_1m", "station_label", "model_label", "rate_label"], sw)
    tp = []
    for vend, t in D["tiers"].items():
        for tier, vals in t.items():
            for i, p in enumerate(vals):
                if p:
                    tp.append([M[i], vend, tier, p["model"], p["v"], p.get("in", ""), p.get("out", "")])
    write(root, "prepped_tier_prices_monthly.csv",
          ["month", "vendor", "tier", "model", "blended_price_per_1m", "input_price_per_1m", "output_price_per_1m"], tp)
    vs = D["vendor_share"]
    write(root, "prepped_vendor_share.csv", ["month", "source", "vendor", "token_share"],
          [[vs["month"], src, "Everyone else" if p["name"] == "Other" else p["name"], round(p["share"], 6)]
           for src, key in [(f"{D['meta']['company']} (mock)", "company"), ("OpenRouter market (real)", "market")] for p in vs[key]])
    # monthly cost by vendor (seat licenses + API usage), straight from the spend fact table
    vcost = {}
    with open(os.path.join(root, "data", "fact_ai_spend_monthly.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            vcost[(r["month"], r["vendor"])] = vcost.get((r["month"], r["vendor"]), 0.0) + float(r["cost_usd"])
    write(root, "prepped_vendor_monthly.csv", ["month", "vendor", "cost_usd"],
          [[m, v, round(c, 2)] for (m, v), c in sorted(vcost.items())])
    write(root, "prepped_price_changes.csv", ["change_date", "month_label", "title", "detail"],
          [[e["date"], mlab(e["date"][:7] + "-01", True), e["title"], e["text"].split(" Seen in")[0]] for e in D["price_events"]])

    # ---------------- usage page
    seat = D["seats"]
    oai, ant = seat.get("SEAT-CHAT-OAI"), seat.get("SEAT-CHAT-ANT")
    util = lambda p, i: p["active"][i] / p["assigned"][i] if p and p["assigned"][i] else None  # noqa: E731
    per_seat = D["seat_value"][lf] / ((oai["active"][lf] if oai else 0) + (ant["active"][lf] if ant else 0))
    kpi("Usage", "", f"Input Read From Cache, {mlab(M[lf])}", pct(hit[lf]), "", f"{pct(hit[prev])} in {mlab(M[prev], True)}")
    kpi("Usage", "", "Cache Savings, 2026", money(S["cache_sav2026"]), "", f"API bill {money(S['api2026'])}")
    kpi("Usage", "", "Batch Savings, 2026", money(S["batch_sav2026"]), "", "from batch API discounts")
    kpi("Usage", "", f"Chat Seats in Use, {mlab(M[lf])}", pct(util(oai, lf)), "", f"{pct(util(oai, prev))} in {mlab(M[prev], True)}")
    kpi("Usage", "", f"API Value of Chat per Active Seat, {mlab(M[lf])}", money(per_seat), "", "per month, against a $40 to $45 seat")
    write(root, "prepped_aei_topics.csv", ["topic", "economic_index_share_pct", "company_share_pct", "use_cases", "value_text"],
          [[t["topic"], t["aei"], t["company"], t["use_cases"], f"{nf(t['company'], 1)}% vs {nf(t['aei'], 1)}%"] for t in D["topics"]])
    vals = sorted(v for _, v in D["daily"] if v > 0)
    q = lambda p: vals[min(len(vals) - 1, int(p * (len(vals) - 1)))]  # noqa: E731
    cuts = [q(.2), q(.4), q(.6), q(.8), q(.95)]
    ev_by_day = {}
    for e in D["events"]:
        ev_by_day.setdefault(e["date"], []).append(e["title"])
    daily = []
    for dt, v in D["daily"]:
        b = 0
        while b < len(cuts) and v > cuts[b]:
            b += 1
        daily.append([dt, round(v, 2), b, "; ".join(ev_by_day.get(dt, []))])
    write(root, "prepped_daily_api.csv", ["date", "api_cost_usd", "cost_step", "events"], daily)
    write(root, "prepped_kpis.csv", ["page", "department", "kpi_order", "label", "value", "delta_arrow", "delta_text", "tone"], kpis)
    print("calendar steps at", [money(c) for c in cuts])


if __name__ == "__main__":
    main()
