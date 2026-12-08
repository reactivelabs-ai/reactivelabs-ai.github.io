#!/usr/bin/env python3
"""Refresh the numbers on the homepage from the public Hugging Face API (run daily by workflows/refresh.yml).

index.html (built by tools/site.py in the lab's repo) carries the plot data in `window.SITE` and each dataset's
downloads and likes in elements marked data-k="dl:<name>" and data-k="lk:<name>". This appends today's reading to the
plot (all datasets, and each plotted dataset) and rewrites those numbers. Standard library only; no secrets.
"""
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

URL = ("https://huggingface.co/api/datasets?author=reactive-labs&limit=1000"
       "&expand[]=downloadsAllTime&expand[]=likes")
PAGE = Path(__file__).resolve().parent.parent / "index.html"


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "reactivelabs-site-refresh"})
    for wait in (20, 60, 0):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            if not wait:
                raise
            time.sleep(wait)


def main():
    page = PAGE.read_text()
    items = {it["id"].split("/")[-1]: it for it in fetch() or []}
    if not items:
        raise SystemExit("HF returned no datasets; not writing")
    dl = {n: int(it.get("downloadsAllTime") or 0) for n, it in items.items()}
    lk = {n: int(it.get("likes") or 0) for n, it in items.items()}
    m = re.search(r"<script>window\.SITE=(.*?)</script>", page, re.S)
    site = json.loads(m.group(1))
    now = int(datetime.now(timezone.utc).timestamp())
    total = sum(dl.values())
    D = site["downloads"]
    old = D["total"][-1][1]
    if total != old:
        D["total"].append([now, total])
    for s in D["top"]:
        if s.get("id") in dl and (not s["pts"] or s["pts"][-1][1] != dl[s["id"]]):
            s["pts"].append([now, dl[s["id"]]])
    page = page[:m.start(1)] + json.dumps(site, separators=(",", ":")) + page[m.end(1):]
    for key, vals, fmt in (("dl", dl, "{:,}"), ("lk", lk, "{}")):
        for n, v in vals.items():
            page = re.sub(rf'(data-k="{key}:{re.escape(n)}">)[^<]*(<)', lambda mm: mm.group(1) + fmt.format(v) + mm.group(2), page)
    day = datetime.now(timezone.utc).date().isoformat()
    page = re.sub(r"Hugging Face: [\d,]+ for all datasets as of \d{4}-\d\d-\d\d",
                  f"Hugging Face: {total:,} for all datasets as of {day}", page)
    if page != PAGE.read_text():
        PAGE.write_text(page)
    print(f"{day}: {total:,} downloads (was {old:,}), {len(items)} datasets")


if __name__ == "__main__":
    main()
