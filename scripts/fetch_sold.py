#!/usr/bin/env python3
"""Fetch all single-family homes SOLD in the geofence bounding box over the last N months (default 24m)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.apify import run_actor, zillow_search_url

out = sys.argv[1]
months = sys.argv[2] if len(sys.argv) > 2 else "24m"
url = zillow_search_url(-80.1750, -80.1150, 26.4086, 26.5720, sold_months=months)
items, st = run_actor("maxcopell~zillow-scraper", {"searchUrls": [{"url": url}], "extractionMethod": "PAGINATION_WITH_ZOOM_IN"})
json.dump(items, open(out, "w"))
print(f"DONE {len(items)} sold listings, cost ${st.get('usageTotalUsd')}")
