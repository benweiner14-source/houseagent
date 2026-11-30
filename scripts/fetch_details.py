#!/usr/bin/env python3
"""Run Apify's Zillow detail scraper on a CSV of Zillow URLs and save raw results.

Usage: python3 scripts/fetch_details.py data/seed_leads.csv data/raw_details.json
Reads APIFY_TOKEN from the environment (never printed or written to disk).
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request

ACTOR = "maxcopell~zillow-detail-scraper"
API = "https://api.apify.com/v2"


def call(method, path, body=None):
    token = os.environ["APIFY_TOKEN"]
    sep = "&" if "?" in path else "?"
    req = urllib.request.Request(
        f"{API}{path}{sep}token={token}",
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main(csv_path, out_path):
    with open(csv_path, newline="", encoding="utf-8") as f:
        urls = [row["zillow_url"] for row in csv.DictReader(f) if row.get("zillow_url")]
    print(f"{len(urls)} URLs")

    run = call("POST", f"/acts/{ACTOR}/runs", {
        "startUrls": [{"url": u} for u in urls],
        "propertyStatus": "FOR_SALE",
    })["data"]
    run_id, ds = run["id"], run["defaultDatasetId"]
    print("run", run_id)

    while True:
        status = call("GET", f"/actor-runs/{run_id}")["data"]
        print(" ", status["status"], status.get("usageTotalUsd"))
        if status["status"] in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            break
        time.sleep(10)
    if status["status"] != "SUCCEEDED":
        sys.exit(f"run ended {status['status']}")

    items = call("GET", f"/datasets/{ds}/items?clean=true&format=json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(items, f)
    print(f"saved {len(items)} items -> {out_path}; cost ${status.get('usageTotalUsd')}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
