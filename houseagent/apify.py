"""Minimal Apify REST helper. Reads APIFY_TOKEN from the environment; never prints it."""
import json
import os
import time
import urllib.parse
import urllib.request

API = "https://api.apify.com/v2"


def call(method, path, body=None, timeout=300):
    sep = "&" if "?" in path else "?"
    req = urllib.request.Request(
        f"{API}{path}{sep}token={os.environ['APIFY_TOKEN']}",
        data=json.dumps(body).encode() if body is not None else None,
        method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def run_actor(actor, input_, poll=10, log=print):
    """Start an actor, wait for it, return (dataset_items, run_info)."""
    run = call("POST", f"/acts/{actor}/runs", input_)["data"]
    log(f"run {run['id']} started")
    while True:
        st = call("GET", f"/actor-runs/{run['id']}")["data"]
        log(f"  {st['status']} usage=${st.get('usageTotalUsd') or 0:.3f}")
        if st["status"] in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            break
        time.sleep(poll)
    if st["status"] != "SUCCEEDED":
        raise RuntimeError(f"actor run ended {st['status']}")
    items, offset = [], 0
    while True:
        page = call("GET", f"/datasets/{st['defaultDatasetId']}/items?clean=true&format=json&limit=1000&offset={offset}")
        items += page
        if len(page) < 1000:
            break
        offset += 1000
    return items, st


def zillow_search_url(west, east, south, north, sold_months="24m", extra_filters=None):
    fs = {k: {"value": False} for k in ["fsba", "fsbo", "nc", "cmsn", "auc", "fore", "pmf", "pf", "tow", "mf", "con", "apa", "manu", "apco", "lot"]}
    fs.update({"rs": {"value": True}, "sort": {"value": "globalrelevanceex"}, "doz": {"value": sold_months}})
    fs.update(extra_filters or {})
    state = {"pagination": {}, "isMapVisible": True,
             "mapBounds": {"west": west, "east": east, "south": south, "north": north},
             "filterState": fs, "isListVisible": True}
    return "https://www.zillow.com/homes/recently_sold/?searchQueryState=" + urllib.parse.quote(json.dumps(state, separators=(",", ":")))


def zillow_forsale_url(west, east, south, north, max_price=400000, max_sqft=2000):
    """Active single-family listings (agent, FSBO, bank-owned) in a bounding box."""
    fs = {k: {"value": False} for k in ["nc", "cmsn", "auc", "pmf", "pf", "tow", "mf", "con", "apa", "manu", "apco", "lot", "rs", "pnd"]}
    fs.update({"fsba": {"value": True}, "fsbo": {"value": True}, "fore": {"value": True},
               "price": {"max": max_price}, "sqft": {"max": max_sqft}, "sort": {"value": "globalrelevanceex"}})
    state = {"pagination": {}, "isMapVisible": True,
             "mapBounds": {"west": west, "east": east, "south": south, "north": north},
             "filterState": fs, "isListVisible": True}
    return "https://www.zillow.com/homes/for_sale/?searchQueryState=" + urllib.parse.quote(json.dumps(state, separators=(",", ":")))
