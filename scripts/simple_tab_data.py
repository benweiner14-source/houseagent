#!/usr/bin/env python3
"""Rows for the 'Price Targets' tab: listing + closest example flip (or renovated resale) in the same community."""
import json, sys
from datetime import datetime
sys.path.insert(0, ".")
from houseagent.community import community

rows = json.load(open("data/final_listings.json"))
REMOVED = {"5061 FORSYTHIA Street", "15724 BOTTLEBRUSH Circle", "6803 Bitterbush Place", "11585 Augustus Drive", "11564 Augustus Drive", "8069 KEY WEST Lane", "5379 Brookview Drive", "12208 Country Greens Boulevard"}
upd = lambda d: d["photo_score"] is not None and d["photo_score"] <= 3.5
ranked = [d for d in rows if d["passes_all"] and "arv" in d]
watch = [d for d in rows if set(d["fails"]) == {"dom<30"} and "arv" in d]
sel = [d for d in ranked + watch if d["address"] not in REMOVED and not upd(d) and d["discount_needed"] <= 0.30]
sel.sort(key=lambda d: d["discount_needed"])

flips = json.load(open("data/flipstudy/flips.json"))
verified = json.load(open("data/verified_renovated_comps.json"))
homes = json.load(open("data/flipstudy/homes_sold_24m.json"))
hist = json.load(open("data/sold_history.json")); smap = json.load(open("data/flipstudy/street_map.json")); pref = json.load(open("houseagent/config.json"))["preferred_communities"]
d_ = lambda s: datetime.strptime(s[:10], "%Y-%m-%d")
# broader pairs (<=24 months, >=12% gain) keyed by community
pairs = []
for r in hist:
    c = community(r, smap, pref); sf = r.get("livingArea") or 0
    ev = sorted((e for e in r.get("listingPriceHistory") or [] if e["event"] == "Sold" and e.get("price")), key=lambda e: e["date"])
    ded = []
    for e in ev:
        if ded and abs((d_(e["date"]) - d_(ded[-1]["date"])).days) <= 14: continue
        ded.append(e)
    for a, b in zip(ded, ded[1:]):
        hold = (d_(b["date"]) - d_(a["date"])).days
        if d_(b["date"]) >= datetime(2024, 11, 30) and hold <= 730 and a["price"] >= 50000 and b["price"] > a["price"] * 1.12 and sf:
            pairs.append(dict(community=c, address=r["listingAddress"]["street"], url=r.get("propertyUrl"), sqft=sf, buy=a["price"], sell=b["price"], hold=hold))
out = []
for d in sel:
    c = d["community"].upper(); sf = d["sqft"]
    if c == "UNKNOWN":
        out.append(dict(address=d["address"], url=d["url"], community=d["community"].title(), sqft=sf, ask=d["ask"], discount=d["discount_needed"], confidence=d["confidence"], example=None)); continue
    cand = [p for p in pairs if "#" not in (p["address"] or "") and ( p["community"].upper() == c or (c.startswith("TUSCANY PAR") and p["community"].upper().startswith("TUSCANY PAR")))]
    ex = None
    if cand:
        ex = min(cand, key=lambda p: (abs(p["sqft"] - sf) / sf, p["hold"])); ex = dict(ex, kind=f"Flip, held {round(ex['hold'] / 30.4)} months")
    else:
        vc = [v for v in verified if v["community"].upper() == c]
        pool = [h for h in homes if h["subdivision"].upper() == c and 0.7 * sf <= h["sqft"] <= 1.3 * sf and "#" not in (h["address"] or "")]
        if vc:
            v = min(vc, key=lambda v: abs(v["sqft"] - sf)); ex = dict(address=v["address"], url=v["url"], sqft=v["sqft"], buy=None, sell=v["sold_price"], kind="Resale only, renovated (no flip found)")
        elif pool:
            h = max(pool, key=lambda h: h["ppsf"]); ex = dict(address=h["address"], url=h["url"], sqft=h["sqft"], buy=None, sell=h["sold_price"], kind="Resale only, top sale (no flip found)")
    out.append(dict(address=d["address"], url=d["url"], community=d["community"].title(), sqft=sf, ask=d["ask"], discount=d["discount_needed"], confidence=d["confidence"], example=ex))
json.dump(out, open("data/simple_tab_rows.json", "w"), indent=1)
print(len(out), "rows")
for o in out:
    e = o["example"]
    print(f"{o['address'][:26]:26} {o['community'][:18]:18} {o['sqft']:>5}sf ask {o['ask']:>8,} disc {o['discount']:.0%} {o['confidence']:6} | " + (f"{e['address'][:24]} {e['sqft']}sf buy {e['buy']} sell {e['sell']} [{e['kind']}]" if e else "NO EXAMPLE"))
