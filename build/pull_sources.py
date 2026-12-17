"""Pull the public sources behind the AI Usage POC.

1. LiteLLM's open price file (BerriAI/litellm, MIT license): the version that was
   current on the 1st of each month from January 2025 to this month, plus today's.
   Each version is found with one GitHub API call and fetched with one raw download.
2. Anthropic Economic Index (CC BY): the 1P API file of the June 2026 release and
   its data documentation.

Everything lands under raw/ with one folder per download. Run from the POC folder:

    python -I build\\pull_sources.py --out .

Options: --skip-litellm, --skip-aei, --force (re-download files already present).
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

UA = "ai-usage-poc-builder/1.0"
REPO = "BerriAI/litellm"
PRICE_PATH = "model_prices_and_context_window.json"
FIRST_MONTH = dt.date(2025, 1, 1)

AEI_BASE = "https://huggingface.co/datasets/Anthropic/EconomicIndex/resolve/main/"
AEI_RELEASE = "release_2026_06_26"
AEI_FILES = [
    "data/aei_1p_api_2026-06-26.csv",
    "data_documentation.md",
]


def http_get(url, accept=None):
    headers = {"User-Agent": UA}
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read(), resp.headers


def download(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as resp, open(tmp, "wb") as fh:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)
    os.replace(tmp, dest)
    return os.path.getsize(dest)


def month_starts(first, last):
    d = first
    while d <= last:
        yield d
        d = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def last_commit_before(until_iso):
    q = {"path": PRICE_PATH, "per_page": "1"}
    if until_iso:
        q["until"] = until_iso
    url = f"https://api.github.com/repos/{REPO}/commits?" + urllib.parse.urlencode(q)
    body, headers = http_get(url, accept="application/vnd.github+json")
    rows = json.loads(body)
    remaining = headers.get("X-RateLimit-Remaining")
    if not rows:
        return None, remaining
    c = rows[0]
    return {
        "sha": c["sha"],
        "commit_date": c["commit"]["committer"]["date"],
        "message": c["commit"]["message"].splitlines()[0][:200],
    }, remaining


def pull_litellm(out, force):
    root = os.path.join(out, "raw", "litellm")
    os.makedirs(root, exist_ok=True)
    manifest_path = os.path.join(root, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = {m["snapshot_date"]: m for m in json.load(fh)["snapshots"]}

    today = dt.datetime.now(dt.timezone.utc).date()
    targets = [(d.isoformat(), d.isoformat() + "T00:00:00Z") for d in month_starts(FIRST_MONTH, today)]
    targets.append((today.isoformat(), None))  # the current file

    calls = downloads = 0
    for snap, until in targets:
        dest = os.path.join(root, snap, PRICE_PATH)
        if not force and snap in manifest and os.path.exists(dest):
            continue
        info, remaining = last_commit_before(until)
        calls += 1
        if info is None:
            print(f"  {snap}: no commit found", file=sys.stderr)
            continue
        raw_url = f"https://raw.githubusercontent.com/{REPO}/{info['sha']}/{PRICE_PATH}"
        size = download(raw_url, dest)
        downloads += 1
        manifest[snap] = {"snapshot_date": snap, "as_of": until or "latest", **info,
                          "raw_url": raw_url, "bytes": size}
        print(f"  {snap}: commit {info['sha'][:10]} of {info['commit_date']}  {size/1e6:.1f} MB"
              f"  (GitHub calls left this hour: {remaining})")
        time.sleep(0.5)

    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump({"repo": REPO, "path": PRICE_PATH, "license": "MIT",
                   "pulled_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                   "snapshots": [manifest[k] for k in sorted(manifest)]}, fh, indent=1)
    print(f"LiteLLM: {calls} GitHub API calls, {downloads} downloads, {len(manifest)} snapshots on disk")


def pull_aei(out, force):
    root = os.path.join(out, "raw", "economic_index", AEI_RELEASE)
    for rel in AEI_FILES:
        dest = os.path.join(root, rel.replace("/", os.sep))
        if os.path.exists(dest) and not force:
            print(f"  {rel}: already on disk")
            continue
        size = download(AEI_BASE + AEI_RELEASE + "/" + rel, dest)
        print(f"  {rel}: {size/1e6:.1f} MB")
    print("Economic Index: done")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=".")
    ap.add_argument("--skip-litellm", action="store_true")
    ap.add_argument("--skip-aei", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if not a.skip_litellm:
        pull_litellm(a.out, a.force)
    if not a.skip_aei:
        pull_aei(a.out, a.force)


if __name__ == "__main__":
    main()
