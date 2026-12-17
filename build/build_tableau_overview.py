"""Write data/prepped_overview_monthly.csv: one row per month and department, ready for the Tableau overview.

Spend by cost-category group, budget, headcount and token totals sit side by side in one table, so the
Overview dashboard needs no relationships or blends. top_use_case repeats each department's biggest use case
(most list-price value over all months) on every row, for the Departments views. Built from the other CSVs in data/.

Run from the POC folder after build_mock_company.py:
    python -I build\\build_tableau_overview.py --root .
"""
import argparse
import collections
import csv
import os

GROUP = {
    "Coding agent": "spend_coding_agent_usd",
    "Seat licenses": "spend_seat_licenses_usd",
    "Internal app": "spend_internal_apps_usd",
    "Agent workflow": "spend_agents_batch_other_usd",
    "Batch job": "spend_agents_batch_other_usd",
    "Embeddings": "spend_agents_batch_other_usd",
    "Image generation": "spend_agents_batch_other_usd",
}
COLS = ["month", "department", "division", "headcount", "budget_usd", "spend_usd",
        "spend_coding_agent_usd", "spend_seat_licenses_usd", "spend_internal_apps_usd", "spend_agents_batch_other_usd",
        "api_cost_usd", "seat_cost_usd", "total_tokens", "list_price_value_usd", "top_use_case"]


def read(root, name):
    with open(os.path.join(root, "data", name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = ap.parse_args().root
    rows = collections.defaultdict(lambda: collections.Counter())
    meta = {}
    division = {r["department"]: r["division"] for r in read(root, "dim_department.csv")}
    for r in read(root, "fact_ai_budget_monthly.csv"):
        k = (r["month"], r["department"])
        rows[k]["budget_usd"] += float(r["budget_usd"])
        meta[k] = int(r["headcount"])
    for r in read(root, "fact_ai_spend_monthly.csv"):
        k = (r["month"], r["department"])
        v = float(r["cost_usd"])
        rows[k][GROUP[r["cost_category"]]] += v
        rows[k]["spend_usd"] += v
        rows[k]["seat_cost_usd" if r["cost_category"] == "Seat licenses" else "api_cost_usd"] += v
    top_uc = collections.defaultdict(collections.Counter)
    for r in read(root, "fact_ai_usage_daily.csv"):
        k = (r["date"][:7] + "-01", r["department"])
        rows[k]["total_tokens"] += int(r["total_tokens"])
        rows[k]["list_price_value_usd"] += float(r["list_price_value_usd"])
        # same rule as the HTML dashboards: the use case with the most list-price value, all months
        top_uc[r["department"]][r["use_case"]] += float(r["list_price_value_usd"])
    top = {d: c.most_common(1)[0][0] for d, c in top_uc.items()}
    out = os.path.join(root, "data", "prepped_overview_monthly.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        for (m, dept) in sorted(rows):
            c = rows[(m, dept)]
            w.writerow([m, dept, division.get(dept, ""), meta.get((m, dept), 0)] +
                       [round(c[col], 2) if col != "total_tokens" else int(c[col]) for col in COLS[4:-1]] +
                       [top.get(dept, "")])
    print(f"wrote {out}: {len(rows)} rows")


if __name__ == "__main__":
    main()
