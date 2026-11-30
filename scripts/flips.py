#!/usr/bin/env python3
"""Find flips (two sales <= N days apart, resale inside the last 24 months) and build per-neighborhood price stats.

Usage: flips.py sold_history.json sold_search.json outdir [max_hold_days=365]
"""
import csv, json, os, re, statistics as st, sys
from datetime import datetime, timedelta

hist_path, search_path, outdir = sys.argv[1:4]
MAX_HOLD = int(sys.argv[4]) if len(sys.argv) > 4 else 365
os.makedirs(outdir, exist_ok=True)
search = {str(r["zpid"]): r for r in json.load(open(search_path))}
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.community import build_street_map, community
cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "houseagent", "config.json")))
PREFERRED = set(cfg.get("preferred_communities", []))
CUTOFF = datetime(2026, 11, 30) - timedelta(days=730)


def d(s):
    return datetime.strptime(s[:10], "%Y-%m-%d")


def norm_sub(s):
    s = (s or "UNKNOWN").upper().strip()
    s = re.sub(r"\b(SEC(?:TION)?|PH(?:ASE)?|PHASE|UNIT|PLAT|REPLAT|AMD|AMENDED)\b\.?\s*[A-Z0-9\-]*\s*$", "", s).strip()
    s = re.sub(r"[\s\-]+(\d+|[IVX]+)$", "", s).strip()
    s = re.sub(r"\s+(\d+|[IVX]+)$", "", s).strip()
    return s or "UNKNOWN"


def sales_of(rec):
    ev = sorted((e for e in rec.get("listingPriceHistory") or [] if e.get("event") == "Sold" and e.get("price")), key=lambda e: e["date"])
    out = []
    for e in ev:  # collapse duplicate MLS + public-record rows for the same sale
        if out and abs((d(e["date"]) - d(out[-1]["date"])).days) <= 14 and abs(e["price"] - out[-1]["price"]) <= 1000:
            continue
        out.append(e)
    return out


homes, flips = [], []
_hist = json.load(open(hist_path))
SMAP = build_street_map(_hist, cfg.get("preferred_communities", []))
json.dump(SMAP, open(os.path.join(outdir, "street_map.json"), "w"), indent=1)
for rec in _hist:
    zpid = str(rec.get("zpid"))
    s = search.get(zpid, {})
    addr = rec.get("listingAddress") or {}
    sqft = rec.get("livingArea") or s.get("livingArea")
    sales = sales_of(rec)
    if not sales or not sqft:
        continue
    last = sales[-1]
    if d(last["date"]) < CUTOFF:
        continue
    sub = community(rec, SMAP, cfg.get("preferred_communities", []))
    home = dict(zpid=zpid, address=addr.get("street"), city=addr.get("city"), zip=addr.get("zipCode"), subdivision=sub,
                raw_subdivision=addr.get("subdivision"), sqft=sqft, year_built=rec.get("yearBuilt"),
                sold_date=last["date"][:10], sold_price=last["price"], ppsf=round(last["price"] / sqft),
                url=rec.get("propertyUrl") or s.get("propertyUrl"), n_photos=len(rec.get("listingPhotos") or []))
    homes.append(home)
    # every consecutive pair whose resale falls inside the 24-month window
    for a, b in zip(sales, sales[1:]):
        hold = (d(b["date"]) - d(a["date"])).days
        if d(b["date"]) < CUTOFF or hold > MAX_HOLD or hold < 0 or a["price"] < 50000:
            continue
        flips.append(dict(home, buy_date=a["date"][:10], buy_price=a["price"], buy_source=a.get("source"),
                          sell_date=b["date"][:10], sell_price=b["price"], hold_days=hold,
                          spread=b["price"] - a["price"], roi_pct=round(100 * (b["price"] - a["price"]) / a["price"], 1),
                          sell_ppsf=round(b["price"] / sqft), buy_ppsf=round(a["price"] / sqft),
                          within_8mo=hold <= 243, profitable_flag=b["price"] > a["price"]))

json.dump(flips, open(os.path.join(outdir, "flips.json"), "w"), indent=1)
json.dump(homes, open(os.path.join(outdir, "homes_sold_24m.json"), "w"))

# ---- neighborhood stats
by = {}
for h in homes:
    by.setdefault(h["subdivision"], []).append(h)
fl = {}
for f in flips:
    fl.setdefault(f["subdivision"], []).append(f)


def q(vals, p):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(p * len(vals)))] if vals else None


rows = []
for sub, hs in by.items():
    prices = [h["sold_price"] for h in hs]; pp = [h["ppsf"] for h in hs]
    fs = fl.get(sub, [])
    gain = [f for f in fs if f["spread"] > 0]
    rows.append(dict(
        subdivision=sub, preferred=any(p in sub.lower() for p in PREFERRED), sales_24m=len(hs),
        median_price=int(st.median(prices)), median_ppsf=int(st.median(pp)), p90_price=q(prices, .9), p90_ppsf=q(pp, .9),
        median_sqft=int(st.median(h["sqft"] for h in hs)),
        flips=len(fs), flips_profitable=len(gain), flips_le_8mo=sum(f["within_8mo"] for f in gain),
        flip_median_buy=int(st.median(f["buy_price"] for f in gain)) if gain else None,
        flip_median_sell=int(st.median(f["sell_price"] for f in gain)) if gain else None,
        flip_median_spread=int(st.median(f["spread"] for f in gain)) if gain else None,
        flip_median_sell_ppsf=int(st.median(f["sell_ppsf"] for f in gain)) if gain else None,
        flip_max_sell=max((f["sell_price"] for f in gain), default=None),
        flip_median_hold_days=int(st.median(f["hold_days"] for f in gain)) if gain else None))
rows.sort(key=lambda r: (-r["flips_profitable"], -r["sales_24m"]))
with open(os.path.join(outdir, "neighborhood_stats.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"{len(homes)} homes sold in last 24m (<=2000sf); flips (<= {MAX_HOLD}d hold): {len(flips)}; profitable: {sum(f['spread']>0 for f in flips)}; <=8mo profitable: {sum(f['spread']>0 and f['within_8mo'] for f in flips)}")
