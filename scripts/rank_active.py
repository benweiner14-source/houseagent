#!/usr/bin/env python3
"""Rank active listings by ROI using the owner's calculator. Usage: rank_active.py details.json [hurdle=0.15] [rehab_psf=67] [max_sqft=2000]"""
import json, os, re, statistics as st, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.filters import load_config, evaluate
from houseagent.flipcalc import flip, Assumptions
from houseagent.community import community

det = json.load(open(sys.argv[1])); H = float(sys.argv[2]) if len(sys.argv) > 2 else 0.15
PSF = float(sys.argv[3]) if len(sys.argv) > 3 else 67; MAXSF = int(sys.argv[4]) if len(sys.argv) > 4 else 2000
cfg = load_config(); cfg["criteria"]["max_sqft"] = MAXSF


def norm_sub(s):
    s = (s or "UNKNOWN").upper().strip()
    s = re.sub(r"\b(SEC(?:TION)?|PH(?:ASE)?|PHASE|UNIT|PLAT|REPLAT|AMD|AMENDED)\b\.?\s*[A-Z0-9\-]*\s*$", "", s).strip()
    s = re.sub(r"[\s\-]+(\d+|[IVX]+)$", "", s).strip(); s = re.sub(r"\s+(\d+|[IVX]+)$", "", s).strip()
    s = re.sub(r"\s+POD\s+[A-Z0-9]+$", "", s).strip()
    return s or "UNKNOWN"


homes = [h for h in json.load(open("data/flipstudy/homes_sold_24m.json")) if 900 <= h["sqft"] <= 2000]
by = {}
SMAP = json.load(open("data/flipstudy/street_map.json")); PREF = cfg.get("preferred_communities", [])
for h in homes: by.setdefault(h["subdivision"], []).append(h)
q = lambda v, p: sorted(v)[min(len(v) - 1, int(p * len(v)))]
psf = {s: (q([h["ppsf"] for h in v], .75), q([h["ppsf"] for h in v], .90), len(v)) for s, v in by.items() if len(v) >= 8 and s != "UNKNOWN"}


def maxbuy(arv, sq, a, h):
    f = lambda p: flip(p, arv, sq, PSF, a)
    p0, p1 = f(0), f(1e5)
    return ((p0["profit"]) - h * p0["equity"]) / (-(p1["profit"] - p0["profit"]) / 1e5 + h * (p1["equity"] - p0["equity"]) / 1e5)


rows = []
for rec in det:
    e = evaluate(rec, cfg)
    sub = community(rec, SMAP, PREF); sq = e["sqft"]; ask = e["price"]
    hoa = e["hoa_monthly"] if e["hoa_monthly"] is not None else 0
    d = dict(address=e["address"], city=e["city"], sub=sub, sqft=sq, ask=ask, dom=e["dom"], year=e["year_built"], hoa=hoa, passes=e["passes"],
             fails=e["fails"], verify=e["verify_detached"], roof=e["roof_status"] + (f" {e['roof_year']}" if e["roof_year"] else ""),
             text=e["text_score"], preferred=",".join(e["preferred"]), url=e["url"])
    if sub in psf and sq and ask:
        a = Assumptions(hoa_monthly=hoa)
        for tag, ppsf in (("p75", psf[sub][0]), ("p90", psf[sub][1])):
            arv = ppsf * sq; r = flip(ask, arv, sq, PSF, a)
            d.update({f"arv_{tag}": arv, f"roi_{tag}": r["roi"], f"profit_{tag}": r["profit"], f"max_{tag}": maxbuy(arv, sq, a, H)})
        d["comps"] = psf[sub][2]
    rows.append(d)
json.dump(rows, open("data/active_ranked.json", "w"), indent=1)
ok = [r for r in rows if r["passes"]]
print(f"{len(rows)} detailed listings; pass hard filters (<= {MAXSF} sf): {len(ok)}; with neighborhood comps: {sum('arv_p75' in r for r in ok)}")
import collections; print("fail reasons:", dict(collections.Counter(x for r in rows for x in r['fails'])))
print(f"\nRanked by ROI at ask, rehab ${PSF:.0f}/sf, hurdle {H:.0%}.  ARV p75/p90 = neighborhood $/sf percentile x sqft")
print(f"{'address':26}{'neighborhood':22}{'sf':>5} {'ask':>8} {'dom':>4} {'hoa':>4} | {'ARVp75':>7} {'ROI':>5} {'max@'+str(int(H*100)):>7} | {'ARVp90':>7} {'ROI':>5} {'max@'+str(int(H*100)):>7} | roof / flags")
for r in sorted([x for x in ok if 'arv_p75' in x], key=lambda x: -x['roi_p90']):
    print(f"{r['address'][:25]:26}{r['sub'][:21]:22}{r['sqft']:>5} {r['ask']:>8,} {r['dom']:>4} {r['hoa']:>4.0f} | {r['arv_p75']:>7,.0f} {r['roi_p75']:>5.0%} {r['max_p75']:>7,.0f} | {r['arv_p90']:>7,.0f} {r['roi_p90']:>5.0%} {r['max_p90']:>7,.0f} | {r['roof'][:14]}{' VERIFY' if r['verify'] else ''}")
print("\nno comps:", sorted({r['sub'] for r in ok if 'arv_p75' not in r}))
