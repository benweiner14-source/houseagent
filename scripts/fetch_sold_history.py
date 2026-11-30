#!/usr/bin/env python3
"""Run Zillow detail scraper (RECENTLY_SOLD) on the sold search results to get sale history + subdivision."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.apify import run_actor

src, out = sys.argv[1], sys.argv[2]
rows = json.load(open(src))
urls = [{"url": r["propertyUrl"]} for r in rows if r.get("propertyUrl")]
print(len(urls), "urls", flush=True)
items, st = run_actor("maxcopell~zillow-detail-scraper", {"startUrls": urls, "propertyStatus": "RECENTLY_SOLD"}, poll=20, log=lambda m: print(m, flush=True))
json.dump(items, open(out, "w"))
print(f"DONE {len(items)} items, cost ${st.get('usageTotalUsd')}", flush=True)
