#!/usr/bin/env python3
"""Cross-check ARV with LOCAL comps: sold SFR within RADIUS km, sqft +/-25%, last 24 months (from the box-wide sold search)."""
import json, math, os, statistics as st, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.flipcalc import flip, Assumptions
RADIUS = float(sys.argv[1]) if len(sys.argv) > 1 else 0.65; H = float(sys.argv[2]) if len(sys.argv) > 2 else 0.15; PSF = 67
sold = [r for r in json.load(open("data/sold_search.json")) if r.get("listingStatus") == "sold" and r.get("homeType") == "SINGLE_FAMILY"
        and r.get("livingArea") and r.get("listingSoldPrice") and r.get("coordinates")]
rows = json.load(open("data/active_ranked.json"))
det = {r["propertyUrl"]: r for r in json.load(open("data/active475_details.json"))}


def km(a, b):
    p = math.pi / 180; dlat = (b[0] - a[0]) * p; dlon = (b[1] - a[1]) * p
    x = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(x))


def maxbuy(arv, sq, a, h):
    f = lambda p: flip(p, arv, sq, PSF, a)
    p0, p1 = f(0), f(1e5)
    return (p0["profit"] - h * p0["equity"]) / (-(p1["profit"] - p0["profit"]) / 1e5 + h * (p1["equity"] - p0["equity"]) / 1e5)


out = []
for r in rows:
    if not r["passes"]: continue
    d = det.get(r["url"]); c = (d or {}).get("coordinates")
    if not c: continue
    me = (c["latitude"], c["longitude"]); sq = r["sqft"]
    comps = [s["listingSoldPrice"]["amount"] / s["livingArea"] for s in sold
             if 0.75 * sq <= s["livingArea"] <= 1.25 * sq and km(me, (s["coordinates"]["latitude"], s["coordinates"]["longitude"])) <= RADIUS]
    if len(comps) < 6: out.append(dict(r, local_n=len(comps))); continue
    comps.sort(); q = lambda p: comps[min(len(comps) - 1, int(p * len(comps)))]
    a = Assumptions(hoa_monthly=r["hoa"])
    o = dict(r, local_n=len(comps), l_p75=q(.75), l_p90=q(.9))
    for t in ("p75", "p90"):
        arv = o["l_" + t] * sq; fr = flip(r["ask"], arv, sq, PSF, a)
        o["l_arv_" + t] = arv; o["l_roi_" + t] = fr["roi"]; o["l_max_" + t] = maxbuy(arv, sq, a, H)
    out.append(o)
json.dump(out, open("data/active_local.json", "w"), indent=1)
good = [o for o in out if "l_roi_p90" in o]
print(f"radius {RADIUS} km, {len(good)} of {len(out)} passing listings have >=6 local comps; hurdle {H:.0%}, rehab ${PSF}/sf")
print(f"{'address':26}{'community':17}{'sf':>5}{'ask':>9}{'n':>4} | local ARV p75/p90 | ROI@ask p75/p90 | max buy@15 p75/p90 | gap vs p90")
for o in sorted(good, key=lambda o: -o["l_roi_p90"])[:24]:
    print(f"{o['address'][:25]:26}{o['sub'][:16]:17}{o['sqft']:>5}{o['ask']:>9,}{o['local_n']:>4} | {o['l_arv_p75']:>8,.0f} {o['l_arv_p90']:>8,.0f} | {o['l_roi_p75']:>6.0%} {o['l_roi_p90']:>6.0%} | {o['l_max_p75']:>8,.0f} {o['l_max_p90']:>8,.0f} | {1 - o['l_max_p90'] / o['ask']:>4.0%}")
print("\nno local comps:", [(o['address'], o['local_n']) for o in out if 'l_roi_p90' not in o])
