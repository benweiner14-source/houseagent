#!/usr/bin/env python3
"""How high can a community go? Top sales (last 24 mo, similar size) and where an assumed ARV would rank among them."""
import csv, json, statistics as st, sys
homes = json.load(open("data/flipstudy/homes_sold_24m.json"))
FIN = [("7299 Via Genova", "VILLA BORGHESE", 1558, [470516, 523488]),
       ("5537 Parkwalk Cir E", "PARKWALK", 1372, [341628, 395601]),
       ("7625 Caprio Dr", "TUSCANY PAR", 1984, [480128, 542500]),
       ("10072 Armani Dr", "MIZNER FALLS", 1977, [500000]),
       ("7612 Mansfield Hollow Rd", "PINE RIDGE AT DELRAY", 1834, [451164, 482342])]
for name, key, sf, arvs in FIN:
    pool = [h for h in homes if key in h["subdivision"]]
    sim = [h for h in pool if 0.75 * sf <= h["sqft"] <= 1.25 * sf]
    use = sim if len(sim) >= 6 else pool
    tag = f"similar size {int(.75*sf)}-{int(1.25*sf)} sf" if use is sim else "ALL sizes (too few similar)"
    pr = sorted(h["sold_price"] for h in use); pp = sorted(h["ppsf"] for h in use)
    print(f"\n=== {name}: {key} - {len(pool)} sales in 24 mo; using {len(use)} ({tag})")
    print(f"    price median {int(st.median(pr)):,}  p75 {pr[int(.75*len(pr))]:,}  p90 {pr[min(len(pr)-1,int(.9*len(pr)))]:,}  MAX {pr[-1]:,} | $/sf median {int(st.median(pp))}  p90 {pp[min(len(pp)-1,int(.9*len(pp)))]}  MAX {pp[-1]}")
    for arv in arvs:
        apsf = arv / sf
        rank = sum(1 for x in pp if x <= apsf) / len(pp)
        top = pp[-1]
        print(f"    assumed ARV {arv:>8,} (${apsf:.0f}/sf) -> beats {rank:.0%} of sales; vs highest $/sf: {apsf/top-1:+.0%}; vs highest price at your size: {arv/ (pr[-1]*1.0)-1:+.0%} (size-adjusted comparison uses $/sf)")
    print("    TOP SALES (highest $/sf):")
    for h in sorted(use, key=lambda h: -h["ppsf"])[:5]:
        print(f"      {h['address'][:26]:26} {h['sqft']:>5}sf  ${h['sold_price']:>8,}  ${h['ppsf']:>3}/sf  {h['sold_date']}  {h['url']}")

# all communities, ceiling table
by = {}
for h in homes: by.setdefault(h["subdivision"], []).append(h)
rows = []
for s, v in by.items():
    if len(v) < 8 or s == "UNKNOWN": continue
    pp = sorted(h["ppsf"] for h in v); pr = sorted(h["sold_price"] for h in v)
    top = max(v, key=lambda h: h["ppsf"])
    rows.append(dict(community=s, sales=len(v), median_sf=int(st.median(h["sqft"] for h in v)), median_price=int(st.median(pr)), p90_price=pr[int(.9 * len(pr))], max_price=pr[-1],
                     median_ppsf=int(st.median(pp)), p90_ppsf=pp[int(.9 * len(pp))], max_ppsf=pp[-1], top_sale=f"{top['address']} {top['sqft']}sf ${top['sold_price']:,} {top['sold_date']}", top_url=top["url"]))
rows.sort(key=lambda r: -r["max_ppsf"])
with open("data/flipstudy/community_price_ceilings.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"\nwrote data/flipstudy/community_price_ceilings.csv ({len(rows)} communities)")
