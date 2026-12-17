"""Build the real model price history tables from the LiteLLM snapshots in raw/litellm.

Writes, under data/:
  real_model_prices_monthly.csv  one row per model entry per snapshot (USD per 1M tokens)
  real_model_price_changes.csv   one row per entry added, removed or repriced between snapshots

Run from the POC folder:  python -I build\\build_price_history.py --root .
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pricing  # noqa: E402

COMPARE = ["price_input_per_1m", "price_output_per_1m", "price_cache_read_per_1m", "price_per_image"]

MONTHLY_COLS = [
    "snapshot_date", "is_month_start_snapshot", "is_latest_snapshot", "source_commit_date",
    "litellm_key", "provider", "provider_group", "is_first_party_api", "maker", "model_name", "mode",
    "price_input_per_1m", "price_output_per_1m", "price_blended_3to1_per_1m",
    "price_cache_read_per_1m", "price_cache_write_per_1m",
    "price_batch_input_per_1m", "price_batch_output_per_1m", "price_reasoning_output_per_1m",
    "price_per_image", "max_input_tokens", "max_output_tokens", "deprecation_date",
    "first_seen_snapshot", "change_vs_prev", "input_change_pct_vs_prev", "output_change_pct_vs_prev",
]

CHANGE_COLS = [
    "snapshot_date", "prev_snapshot_date", "change_type", "litellm_key", "provider", "provider_group",
    "is_first_party_api", "maker", "model_name", "mode",
    "old_input_per_1m", "new_input_per_1m", "input_change_pct",
    "old_output_per_1m", "new_output_per_1m", "output_change_pct",
    "old_cache_read_per_1m", "new_cache_read_per_1m",
    "old_blended_per_1m", "new_blended_per_1m", "blended_change_pct",
    "old_price_per_image", "new_price_per_image",
]


def pct(old, new):
    if old in (None, 0) or new is None:
        return None
    return round((new - old) / old, 6)


def classify(prev, cur):
    """Compare two price rows. A price that only appears or disappears (e.g. LiteLLM adding a
    cache price it had not recorded) is a 'pricing detail' change, not a price move."""
    deltas, appeared, vanished = [], False, False
    for f in COMPARE:
        a, b = prev.get(f), cur.get(f)
        if a is None and b is None:
            continue
        if a is None:
            appeared = True
            continue
        if b is None:
            vanished = True
            continue
        if abs(a - b) > 1e-9 * max(1.0, abs(a)):
            deltas.append(b - a)
    if deltas:
        if all(d < 0 for d in deltas):
            return "price cut"
        if all(d > 0 for d in deltas):
            return "price increase"
        return "mixed change"
    if appeared and not vanished:
        return "pricing detail added"
    if vanished and not appeared:
        return "pricing detail removed"
    if appeared or vanished:
        return "pricing detail changed"
    return "unchanged"


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return ("%.6f" % v).rstrip("0").rstrip(".") if v != int(v) else str(int(v))
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    raw_root = os.path.join(a.root, "raw", "litellm")
    out_dir = os.path.join(a.root, "data")
    os.makedirs(out_dir, exist_ok=True)

    snaps = pricing.snapshots(raw_root)
    latest = snaps[-1]["snapshot_date"]
    first_seen = {}
    prev_rows, prev_snap = None, None
    n_monthly = n_changes = 0
    with open(os.path.join(out_dir, "real_model_prices_monthly.csv"), "w", newline="", encoding="utf-8") as fm, \
         open(os.path.join(out_dir, "real_model_price_changes.csv"), "w", newline="", encoding="utf-8") as fc:
        wm = csv.DictWriter(fm, MONTHLY_COLS)
        wc = csv.DictWriter(fc, CHANGE_COLS)
        wm.writeheader()
        wc.writeheader()
        for s in snaps:
            snap = s["snapshot_date"]
            data = pricing.load_snapshot(raw_root, snap)
            rows = {}
            for key, spec in data.items():
                r = pricing.price_row(key, spec)
                if r:
                    rows[key] = r
            for key in sorted(rows):
                r = rows[key]
                first_seen.setdefault(key, snap)
                if prev_rows is None:
                    change, ip, op = "baseline", None, None
                elif key not in prev_rows:
                    change, ip, op = "new", None, None
                else:
                    p = prev_rows[key]
                    change = classify(p, r)
                    ip = pct(p["price_input_per_1m"], r["price_input_per_1m"])
                    op = pct(p["price_output_per_1m"], r["price_output_per_1m"])
                out = dict(r)
                out.update({
                    "snapshot_date": snap,
                    "is_month_start_snapshot": snap.endswith("-01") and s.get("as_of") != "latest",
                    "is_latest_snapshot": snap == latest,
                    "source_commit_date": s["commit_date"][:10],
                    "first_seen_snapshot": first_seen[key],
                    "change_vs_prev": change,
                    "input_change_pct_vs_prev": ip,
                    "output_change_pct_vs_prev": op,
                })
                wm.writerow({c: fmt(out.get(c)) for c in MONTHLY_COLS})
                n_monthly += 1

                if prev_rows is not None and change not in ("unchanged", "baseline"):
                    p = prev_rows.get(key, {})
                    wc.writerow({c: fmt(v) for c, v in {
                        "snapshot_date": snap, "prev_snapshot_date": prev_snap,
                        "change_type": "added" if change == "new" else change,
                        "litellm_key": key, "provider": r["provider"], "provider_group": r["provider_group"],
                        "is_first_party_api": r["is_first_party_api"], "maker": r["maker"],
                        "model_name": r["model_name"], "mode": r["mode"],
                        "old_input_per_1m": p.get("price_input_per_1m"), "new_input_per_1m": r["price_input_per_1m"],
                        "input_change_pct": pct(p.get("price_input_per_1m"), r["price_input_per_1m"]),
                        "old_output_per_1m": p.get("price_output_per_1m"), "new_output_per_1m": r["price_output_per_1m"],
                        "output_change_pct": pct(p.get("price_output_per_1m"), r["price_output_per_1m"]),
                        "old_cache_read_per_1m": p.get("price_cache_read_per_1m"),
                        "new_cache_read_per_1m": r["price_cache_read_per_1m"],
                        "old_blended_per_1m": p.get("price_blended_3to1_per_1m"),
                        "new_blended_per_1m": r["price_blended_3to1_per_1m"],
                        "blended_change_pct": pct(p.get("price_blended_3to1_per_1m"), r["price_blended_3to1_per_1m"]),
                        "old_price_per_image": p.get("price_per_image"), "new_price_per_image": r["price_per_image"],
                    }.items()})
                    n_changes += 1
            if prev_rows is not None:
                for key in sorted(set(prev_rows) - set(rows)):
                    p = prev_rows[key]
                    wc.writerow({c: fmt(v) for c, v in {
                        "snapshot_date": snap, "prev_snapshot_date": prev_snap, "change_type": "removed",
                        "litellm_key": key, "provider": p["provider"], "provider_group": p["provider_group"],
                        "is_first_party_api": p["is_first_party_api"], "maker": p["maker"],
                        "model_name": p["model_name"], "mode": p["mode"],
                        "old_input_per_1m": p["price_input_per_1m"], "old_output_per_1m": p["price_output_per_1m"],
                        "old_cache_read_per_1m": p["price_cache_read_per_1m"],
                        "old_blended_per_1m": p["price_blended_3to1_per_1m"],
                        "old_price_per_image": p["price_per_image"],
                    }.items()})
                    n_changes += 1
            print(f"  {snap}: {len(rows)} priced entries")
            prev_rows, prev_snap = rows, snap
    print(f"real_model_prices_monthly.csv: {n_monthly} rows; real_model_price_changes.csv: {n_changes} rows")


if __name__ == "__main__":
    main()
