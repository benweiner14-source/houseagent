#!/usr/bin/env python3
"""Rank favorites by safety: depth of comps (done before) and cushion for pricing error."""
import json, statistics as st, sys
sys.path.insert(0, ".")
from houseagent.flipcalc import flip, Assumptions
rows = {d["address"]: d for d in json.load(open("data/final_listings.json"))}
homes = json.load(open("data/flipstudy/homes_sold_24m.json"))
flips = json.load(open("data/flipstudy/flips.json"))
ver = json.load(open("data/verified_renovated_comps.json"))
names = ["7299 Vía Genova", "14537 Shadow Wood Lane", "7767 CORAL LAKE Drive", "7123 Via Genova", "5537 Parkwalk Circle E", "6395 Whispering Wind Way", "8521 LEEWAY Lane", "6605 JOG PALM Drive", "5304 Wycombe Ave"]
PSF, H = 67, 0.15
out = []
for n in names:
    d = rows[n]; c = d["community"].upper(); sf = d["sqft"]; sell = d["arv"] / sf; A = Assumptions(hoa_monthly=d["hoa"])
    allc = [h for h in homes if h["subdivision"].upper() == c] if c != "UNKNOWN" else []
    cmed = st.median(h["ppsf"] for h in allc) if allc else 0
    pool = [h for h in allc if 0.85 * sf <= h["sqft"] <= 1.15 * sf]
    at_or_above = [h for h in pool if h["ppsf"] >= 0.98 * sell]
    ev = [f for f in flips if f["subdivision"].upper() == c and f["roi_pct"] >= 15 and f["sell_ppsf"] >= cmed and 0.7 * sf <= f["sqft"] <= 1.3 * sf] if c != "UNKNOWN" else []
    vv = [v for v in ver if v["community"].upper() == c and 0.7 * sf <= v["sqft"] <= 1.3 * sf]
    sold_ev = [f["sell_ppsf"] for f in ev] + [v["ppsf"] for v in vv if v["address"] not in {f["address"] for f in ev}]
    ev_med = st.median(sold_ev) if sold_ev else None; ev_lo = min(sold_ev) if sold_ev else None; ev_hi = max(sold_ev) if sold_ev else None
    cushion_ev = (ev_med / sell - 1) if ev_med else None
    mo = d["max_buy"]; base = flip(mo, d["arv"], sf, PSF, A)
    # break-even resale (profit 0) at max offer; profit is linear in resale value
    f0, f1 = flip(mo, 1e5, sf, PSF, A), flip(mo, 2e5, sf, PSF, A); slope = (f1["profit"] - f0["profit"]) / 1e5
    be_arv = 1e5 - f0["profit"] / slope; resale_cushion = 1 - be_arv / d["arv"]
    # rehab overrun at max offer until profit 0
    r0 = flip(mo, d["arv"], sf, PSF, A); r1 = flip(mo, d["arv"], sf, PSF * 1.5, A); rs = (r1["profit"] - r0["profit"]) / (0.5 * PSF)
    rehab_overrun = (r0["profit"] / -rs) / PSF
    stress = flip(mo, ev_lo * sf, sf, PSF, A)["roi"] if ev_lo else None
    m10 = flip(mo, d["arv"] * 0.9, sf, PSF, A)["roi"]
    out.append(dict(name=n, ev_lo=ev_lo, ev_hi=ev_hi, stress_lowest=stress, roi_minus10=m10, comm=d["community"], sell=sell, n_pool=len(pool), n_at=len(at_or_above), n_ev=len(set(f["address"] for f in ev) | set(v["address"] for v in vv)),
                    ev_med=ev_med, cushion_ev=cushion_ev, resale_cushion=resale_cushion, rehab_overrun=rehab_overrun, disc=d["discount_needed"], conf=d["confidence"], photo=d["photo_score"],
                    max_ppsf=max([h["ppsf"] for h in pool], default=None), p90=sorted(h["ppsf"] for h in pool)[int(.9 * len(pool))] if pool else None, ev_list=[(f["address"], f["sell_ppsf"]) for f in ev][:4]))
json.dump(out, open("data/safety_rank.json", "w"), indent=1, default=str)
print("(similar size = within 15%; proven = verified renovated sales + flips with >=15% gain and resale at/above community median $/sf, within 30% size)")
print(f"{'listing':26}{'community':18}{'sell$/sf':>8} | {'similar sales':>13} {'at/above sell':>13} {'flips+verif':>11} {'proven med':>10} {'cushion vs proven':>17} | {'resale cushion':>14} {'rehab overrun':>13} | disc  conf")
for o in sorted(out, key=lambda o: (-o["n_at"], -(o["n_ev"]), -(o["cushion_ev"] if o["cushion_ev"] is not None else -9))):
    print(f"{o['name'][:25]:26}{o['comm'][:17]:18}{o['sell']:>8.0f} | {o['n_pool']:>13} {o['n_at']:>13} {o['n_ev']:>11} {('%.0f' % o['ev_med']) if o['ev_med'] else '-':>10} {('%+.0f%%' % (100 * o['cushion_ev'])) if o['cushion_ev'] is not None else '-':>17} | lo-hi proven {('%.0f-%.0f' % (o['ev_lo'], o['ev_hi'])) if o['ev_lo'] else '-':>8} | ROI@lowest proven {('%.0f%%' % (100 * o['stress_lowest'])) if o['stress_lowest'] is not None else '-':>5} ROI@-10% resale {100 * o['roi_minus10']:>4.0f}% | {o['resale_cushion']:>13.1%} {o['rehab_overrun']:>13.0%} | {o['disc']:.0%} {o['conf']}")
for o in out: print(o['name'][:24], '| evidence:', o['ev_list'], '| p90 $/sf', o['p90'], 'max', o['max_ppsf'])
