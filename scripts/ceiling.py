#!/usr/bin/env python3
"""Per-neighborhood price ceiling table for homes <= 1750 sf, sold in the last 24 months, plus the '250 -> 450' test."""
import csv, json, statistics as st, sys
homes = [h for h in json.load(open("data/flipstudy/homes_sold_24m.json")) if h["sqft"] <= 1750 and h["sqft"] >= 900]
flips = [f for f in json.load(open("data/flipstudy/flips.json")) if f["spread"] > 0 and 900 <= f["sqft"] <= 1750]
pref = set(json.load(open("houseagent/config.json"))["preferred_communities"])
target = int(sys.argv[1]) if len(sys.argv) > 1 else 450000
by, fby = {}, {}
for h in homes: by.setdefault(h["subdivision"], []).append(h)
for f in flips: fby.setdefault(f["subdivision"], []).append(f)
q = lambda v, p: sorted(v)[min(len(v) - 1, int(p * len(v)))]
rows = []
for s, hs in by.items():
    if len(hs) < 8 or s == "UNKNOWN": continue
    pr = [h["sold_price"] for h in hs]; pp = [h["ppsf"] for h in hs]; fs = fby.get(s, [])
    rows.append(dict(subdivision=s, preferred="*" if any(p in s.lower() for p in pref) else "", sales=len(hs), median=int(st.median(pr)),
        p75=q(pr, .75), p90=q(pr, .9), top=max(pr), ppsf_med=int(st.median(pp)), ppsf_p90=q(pp, .9),
        n_ge_target=sum(p >= target for p in pr), pct_ge_target=round(100 * sum(p >= target for p in pr) / len(pr)),
        flips=len(fs), flip_sell_med=int(st.median(f["sell_price"] for f in fs)) if fs else "", flip_buy_med=int(st.median(f["buy_price"] for f in fs)) if fs else "",
        flips_ge_target=sum(f["sell_price"] >= target for f in fs)))
rows.sort(key=lambda r: -r["p90"])
with open("data/flipstudy/ceiling_table.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"Homes 900-1750 sf, last 24 months. Target resale = ${target:,}\n")
print(f"{'neighborhood':30}{'':2}{'sales':>5} {'median':>8} {'p75':>8} {'p90':>8} {'top':>8} {'$/sf p90':>8} | {'>=tgt':>5} {'%':>3} | {'flips':>5} {'flipSell':>8} {'flips>=tgt':>10}")
for r in rows:
    print(f"{r['subdivision'][:30]:30}{r['preferred']:2}{r['sales']:>5} {r['median']:>8,} {r['p75']:>8,} {r['p90']:>8,} {r['top']:>8,} {r['ppsf_p90']:>8} | {r['n_ge_target']:>5} {r['pct_ge_target']:>3} | {r['flips']:>5} {str(r['flip_sell_med']):>8} {r['flips_ge_target']:>10}")
