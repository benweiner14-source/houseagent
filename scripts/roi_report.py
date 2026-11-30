#!/usr/bin/env python3
"""ROI-based view using the owner's calculator. Hurdle: ROI >= 10% (profit / cash invested, sheet's 'Annual ROI' column)."""
import json, os, re, statistics as st, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.flipcalc import flip, max_purchase, Assumptions

HURDLE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.10
HOA = json.load(open("data/flipstudy/hoa_by_zpid.json"))
RATES = (40, 70, 100)
homes = [h for h in json.load(open("data/flipstudy/homes_sold_24m.json")) if 900 <= h["sqft"] <= 2000]
flips = [f for f in json.load(open("data/flipstudy/flips.json")) if f["spread"] > 0 and 900 <= f["sqft"] <= 2000]


def norm_sub(s):
    s = (s or "UNKNOWN").upper().strip()
    s = re.sub(r"\b(SEC(?:TION)?|PH(?:ASE)?|PHASE|UNIT|PLAT|REPLAT|AMD|AMENDED)\b\.?\s*[A-Z0-9\-]*\s*$", "", s).strip()
    s = re.sub(r"[\s\-]+(\d+|[IVX]+)$", "", s).strip()
    s = re.sub(r"\s+(\d+|[IVX]+)$", "", s).strip()
    return s or "UNKNOWN"


def max_price_for_roi(arv, sqft, psf, a, hurdle=HURDLE):
    """Purchase price at which ROI == hurdle (profit and equity are both linear in purchase)."""
    p0, p1 = flip(0, arv, sqft, psf, a), flip(1e5, arv, sqft, psf, a)
    pa, pb = p0["profit"], (p1["profit"] - p0["profit"]) / 1e5
    ea, eb = p0["equity"], (p1["equity"] - p0["equity"]) / 1e5
    return (pa - hurdle * ea) / (-pb + hurdle * eb)


# ---------- A. back-test on actual flips (their buy/sell, their cost model, actual hold months)
print("=== A. BACK-TEST: actual flips, owner's cost model, actual hold months and actual HOA per home, insurance/utilities at sheet default ===")
by = {}
for f in flips:
    by.setdefault(f["subdivision"], []).append(f)
allres = {r: [] for r in RATES}
rows = []
for s, fs in by.items():
    res = {r: [] for r in RATES}
    for f in fs:
        a = Assumptions(months=max(f["hold_days"] / 30.4, 1), hoa_monthly=HOA.get(str(f["zpid"])) if HOA.get(str(f["zpid"])) is not None else 640)
        for r in RATES:
            x = flip(f["buy_price"], f["sell_price"], f["sqft"], r, a)["roi"]
            res[r].append(x); allres[r].append(x)
    rows.append((s, len(fs), {r: (st.median(v), sum(x >= HURDLE for x in v)) for r, v in res.items()}))
print(f"All {len(flips)} profitable flips (900-2000 sf): share clearing {HURDLE:.0%} ROI -> " +
      ", ".join(f"${r}/sf: {sum(x >= HURDLE for x in v)}/{len(v)} ({sum(x >= HURDLE for x in v) / len(v):.0%}), median ROI {st.median(v):.0%}" for r, v in allres.items()))
print(f"\n{'neighborhood':30}{'flips':>5} | " + " | ".join(f"${r}/sf: med ROI  clear" for r in RATES))
for s, n, m in sorted(rows, key=lambda x: -x[2][70][0]):
    if n >= 3:
        print(f"{s[:30]:30}{n:>5} | " + " | ".join(f"{m[r][0]:>14.0%}  {m[r][1]}/{n}" for r in RATES))

# ---------- B. what can you pay? max purchase for 10% ROI using neighborhood ARV (p75 $/sf of 24-mo sales)
print(f"\n=== B. MAX PURCHASE PRICE for {HURDLE:.0%} ROI (sheet defaults, 4 months). ARV = neighborhood 75th-pct $/sf x median sqft ===")
hs = {}
for h in homes: hs.setdefault(h["subdivision"], []).append(h)
q = lambda v, p: sorted(v)[min(len(v) - 1, int(p * len(v)))]
out = []
SUBHOA = {}
for s, v in hs.items():
    k = [HOA[h["zpid"]] for h in v if HOA.get(h["zpid"]) is not None]
    SUBHOA[s] = st.median(k) if k else 640
for s, v in hs.items():
    if len(v) < 8 or s == "UNKNOWN": continue
    sq = int(st.median(h["sqft"] for h in v)); arv = q([h["ppsf"] for h in v], .75) * sq
    mp = {r: max_price_for_roi(arv, sq, r, Assumptions(hoa_monthly=SUBHOA[s])) for r in RATES}
    fs = by.get(s, [])
    farv = (st.median(f["sell_ppsf"] for f in fs) * sq) if len(fs) >= 2 else None
    fmp = {r: max_price_for_roi(farv, sq, r, Assumptions(hoa_monthly=SUBHOA[s])) for r in RATES} if farv else None
    out.append((s, len(v), sq, arv, mp, farv, fmp, SUBHOA[s], len(fs)))
print(f"{'neighborhood':28}{'n':>3} {'sf':>5} {'HOA':>4} | {'ARV p75':>8} max buy $40/$70/$100 | flips {'ARV(flip)':>9} max buy $40/$70/$100")
for s, n, sq, arv, mp, farv, fmp, hoa, nf in sorted(out, key=lambda x: -x[4][70]):
    fl_txt = f"{nf:>5} {farv:>9,.0f} {fmp[40]:>8,.0f}{fmp[70]:>8,.0f}{fmp[100]:>8,.0f}" if farv else f"{nf:>5} {'-':>9}"
    print(f"{s[:28]:28}{n:>3} {sq:>5} {hoa:>4.0f} | {arv:>8,.0f} {mp[40]:>8,.0f}{mp[70]:>8,.0f}{mp[100]:>8,.0f} | {fl_txt}")
json.dump([dict(subdivision=s, n=n, sqft=sq, hoa=hoa, arv_p75=arv, max_buy_p75={str(k): v for k, v in mp.items()}, flips=nf, arv_flip=farv, max_buy_flip=({str(k): v for k, v in fmp.items()} if fmp else None)) for s, n, sq, arv, mp, farv, fmp, hoa, nf in out], open("data/flipstudy/max_buy_by_neighborhood.json", "w"), indent=1)

# ---------- C. the 23 scored leads
print(f"\n=== C. SCORED LEADS: ROI at asking price; max buy for {HURDLE:.0%} ROI. HOA = Zillow value if listed else sheet default $640 ===")
leads = json.load(open("data/scored_leads.json")); ana = {r["address"]: r for r in json.load(open("data/analyzed.json"))}
nb = {o[0]: (o[1], o[2], o[3]) for o in out}
psf75 = {s: q([h["ppsf"] for h in v], .75) for s, v in hs.items() if len(v) >= 8}
res = []
for l in leads:
    r = ana[l["address"]]; sub = norm_sub(r["subdivision"]); sq = r["sqft"]; ask = r["price"]
    if sub not in psf75:
        res.append(dict(l, arv=None, note="no comps (<8 sales)")); continue
    arv = psf75[sub] * sq
    hoa = r["hoa_monthly"] if r["hoa_monthly"] else 640
    a = Assumptions(hoa_monthly=hoa)
    d = dict(l, sub=sub, sqft=sq, ask=ask, arv=arv, hoa=hoa, n=nb[sub][0] if sub in nb else None)
    for rr in RATES:
        d[f"roi{rr}"] = flip(ask, arv, sq, rr, a)["roi"]; d[f"profit{rr}"] = flip(ask, arv, sq, rr, a)["profit"]
        d[f"max{rr}"] = max_price_for_roi(arv, sq, rr, a)
    res.append(d)
json.dump(res, open("data/flipstudy/leads_roi.json", "w"), indent=1, default=str)
print(f"{'score':>5} {'address':26}{'subdivision':20}{'sf':>5} {'ask':>8} {'ARV':>8} {'HOA':>5} | ROI@ask  $40   $70  $100 | max buy for hurdle: $40   $70   $100")
for d in sorted([x for x in res if x["arv"]], key=lambda x: -x["roi70"]):
    print(f"{str(d['score']):>5} {d['address'][:25]:26}{d['sub'][:19]:20}{d['sqft']:>5} {d['ask']:>8,} {d['arv']:>8,.0f} {d['hoa']:>5.0f} | {d['roi40']:>12.0%} {d['roi70']:>5.0%} {d['roi100']:>5.0%} | {d['max40']:>14,.0f} {d['max70']:>6,.0f} {d['max100']:>6,.0f}")
for d in res:
    if not d["arv"]: print("no comps:", d["address"], d["score"])
