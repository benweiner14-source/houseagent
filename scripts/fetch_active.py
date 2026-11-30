#!/usr/bin/env python3
"""Pull active listings in the box, filter (geofence, SFR, DOM>=30), then fetch full details. Usage: fetch_active.py out_prefix"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.apify import run_actor, zillow_forsale_url
from houseagent.filters import load_config, in_geofence

out = sys.argv[1]; cfg = load_config(); MAXP = int(sys.argv[2]) if len(sys.argv) > 2 else 400000; MINDOM = int(sys.argv[3]) if len(sys.argv) > 3 else 30
url = zillow_forsale_url(-80.1750, -80.1150, 26.4086, 26.5720, max_price=MAXP)
items, st = run_actor("maxcopell~zillow-scraper", {"searchUrls": [{"url": url}], "extractionMethod": "PAGINATION_WITH_ZOOM_IN"})
json.dump(items, open(out + "_search.json", "w"))
print(f"search: {len(items)} listings, ${st.get('usageTotalUsd')}", flush=True)
keep = []
for r in items:
    c = r.get("coordinates") or {}
    if r.get("homeType") != "SINGLE_FAMILY" or not in_geofence(c.get("latitude"), c.get("longitude"), cfg): continue
    if (r.get("daysOnZillow") or 0) < MINDOM: continue
    keep.append(r)
print(f"after geofence/SFR/DOM>=30: {len(keep)}", flush=True)
det, st2 = run_actor("maxcopell~zillow-detail-scraper", {"startUrls": [{"url": r["propertyUrl"]} for r in keep], "propertyStatus": "FOR_SALE"}, poll=15)
json.dump(det, open(out + "_details.json", "w"))
print(f"DONE details: {len(det)}, ${st2.get('usageTotalUsd')}", flush=True)
