#!/usr/bin/env python3
"""Full analysis of active listings: filters -> community mapping -> ARV (verified comps + ceiling cap) -> owner's flip calculator.

Usage: final_analysis.py details.json out.json [hurdle=0.15] [base_rehab_psf=67]
"""
import json, math, os, statistics as st, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from houseagent.filters import load_config, evaluate
from houseagent.flipcalc import flip, Assumptions
from houseagent.community import build_street_map, community

det = json.load(open(sys.argv[1])); OUT = sys.argv[2]
H = float(sys.argv[3]) if len(sys.argv) > 3 else 0.15
BASE = float(sys.argv[4]) if len(sys.argv) > 4 else 67
ROOF = 38000
cfg = load_config(); cfg["criteria"]["max_sqft"] = 2000
PREF = cfg.get("preferred_communities", [])
hist = json.load(open("data/sold_history.json"))
SMAP = build_street_map(hist + det, PREF); json.dump(SMAP, open("data/flipstudy/street_map.json", "w"), indent=1)
homes = json.load(open("data/flipstudy/homes_sold_24m.json"))           # communities from the previous mapping
HOA = json.load(open("data/flipstudy/hoa_by_zpid.json"))
verified = json.load(open("data/verified_renovated_comps.json"))
sold_all = [r for r in json.load(open("data/sold_search.json")) if r.get("listingStatus") == "sold" and r.get("homeType") == "SINGLE_FAMILY"
            and r.get("livingArea") and r.get("listingSoldPrice") and r.get("coordinates")]
# re-key sold homes by the CURRENT street map so communities match the listings
hist_by_zpid = {str(r["zpid"]): r for r in hist}
for h in homes:
    r = hist_by_zpid.get(str(h["zpid"]))
    if r: h["subdivision"] = community(r, SMAP, PREF)
by = {}
for h in homes:
    if 900 <= h["sqft"] <= 2000: by.setdefault(h["subdivision"], []).append(h)
sub_hoa = {s: st.median([HOA[h["zpid"]] for h in v if HOA.get(h["zpid"]) is not None] or [640]) for s, v in by.items()}
ver_by = {}
for v in verified: ver_by.setdefault(v["community"], []).append(v)

SCORES = {}
for l in json.load(open("data/scored_leads.json")):
    if l["score"] != "": SCORES[l["address"]] = (l["score"], l["note"])
for a, sc, n in [("9628 Crescent View Drive N", 9, "Very 90s: peach tile, pickled-oak china cabinet, pink marble vanity, vaulted ceilings. Lake view"),
                 ("6162 BAY ISLES Drive", 2, "Already renovated (marble-look tile, white shaker, granite)"),
                 ("8521 LEEWAY Lane", 6, "Living areas only: white tile, mirrored wall, vaulted, dark leather furniture; kitchen not seen"),
                 ("7625 CAPRIO Drive", 7, "Occupied; cream tile, old furniture, burl table, piano; kitchen not seen"),
                 ("10072 Armani Drive", 5.5, "Occupied 2002-built; white cabinets + black granite, colored walls; clean not dated"),
                 ("7612 Mansfield Hollow Road", 3.5, "Partly updated: wood-look laminate floors, granite kitchen, staged"),
                 ("14616 Shadow Wood Lane", 3.5, "Redone wood-look floors, maple cabinets + granite + stainless (mid-2010s kitchen); mostly updated"),
                 ("6395 Whispering Wind Way", 4, "New light vinyl plank floors; honey-oak cabinets, granite, herringbone backsplash, stainless; partly updated"),
                 ("7123 Via Genova", 7, "Original: cream tile, Danish-modern furniture, white laminate kitchen with dark Formica, laminate office floor; dated but clean")]:
    SCORES[a] = (sc, n)


def km(a, b):
    p = math.pi / 180; dlat = (b[0] - a[0]) * p; dlon = (b[1] - a[1]) * p
    x = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(x))


def maxbuy(arv, sq, psf, a, h, extra=0.0):
    f = lambda p: flip(p, arv, sq, psf, a, extra=extra)
    p0, p1 = f(0), f(1e5)
    return (p0["profit"] - h * p0["equity"]) / (-(p1["profit"] - p0["profit"]) / 1e5 + h * (p1["equity"] - p0["equity"]) / 1e5)


rows = []
for rec in det:
    e = evaluate(rec, cfg)
    a_ = rec.get("listingAddress") or {}; co = rec.get("coordinates") or {}
    comm = community(rec, SMAP, PREF); sq = e["sqft"]; ask = e["price"]
    rf = rec.get("resoFacts") or {}
    if e["hoa_monthly"] is not None: hoa, hsrc = e["hoa_monthly"], "Zillow"
    elif rf.get("hasAssociation") is False: hoa, hsrc = 0, "no HOA"
    else: hoa, hsrc = sub_hoa.get(comm, 640), "community median" if comm in sub_hoa else "sheet default"
    d = dict(address=e["address"], city=e["city"], zip=e["zip"], community=comm, plat=a_.get("subdivision"), beds=e["beds"], baths=e["baths"], sqft=sq, year=e["year_built"],
             ask=ask, dom=e["dom"], hoa=hoa, hoa_src=hsrc, roof=e["roof_status"] + (f" {e['roof_year']}" if e["roof_year"] else ""),
             passes_all=e["passes"], fails=e["fails"], verify_detached=e["verify_detached"], preferred=",".join(e["preferred"]), text_score=e["text_score"],
             distress_words=", ".join(e["distress_hits"]), url=e["url"], lat=co.get("latitude"), lon=co.get("longitude"))
    sc = next(((v) for k, v in SCORES.items() if (e["address"] or "").startswith(k[:14])), None)
    d["photo_score"], d["photo_note"] = (sc if sc else (None, ""))
    if not (sq and ask):
        rows.append(d); continue
    pool = by.get(comm, [])
    sim = [h for h in pool if 0.75 * sq <= h["sqft"] <= 1.25 * sq]
    use = sim if len(sim) >= 6 else pool
    basis = "community"
    if len(use) < 6 and co.get("latitude"):                       # fallback: nearby sales
        me = (co["latitude"], co["longitude"])
        loc = [s["listingSoldPrice"]["amount"] / s["livingArea"] for s in sold_all if 0.75 * sq <= s["livingArea"] <= 1.25 * sq
               and km(me, (s["coordinates"]["latitude"], s["coordinates"]["longitude"])) <= 0.65]
        if len(loc) >= 6: use_pp = sorted(loc); basis = "nearby sales (low confidence)"
        else: use_pp = []
    else:
        use_pp = sorted(h["ppsf"] for h in use)
    if len(use_pp) < 3:
        d["arv_basis"] = "no comps"; rows.append(d); continue
    q = lambda p: use_pp[min(len(use_pp) - 1, int(p * len(use_pp)))]
    p75, p90 = q(.75), q(.90); cap = use_pp[-2] if len(use_pp) >= 3 else use_pp[-1]; mx = use_pp[-1]
    ver = ver_by.get(comm, [])
    if basis == "community" and len(ver) >= 2:
        base_pp = st.median(v["ppsf"] for v in ver); basis_txt = f"verified renovated comps ({len(ver)})"
    else:
        base_pp = p75; basis_txt = "75th-pct $/sf of similar sales" if basis == "community" else "75th-pct nearby (low confidence)"
    capped = base_pp > p90                      # rule: never above the 90th percentile of similar sales for the BASE case
    base_pp = min(base_pp, p90)
    arv_est = base_pp * sq
    if basis == "community":                      # price guard: never above the 2nd-highest similar sale (don't be the top house)
        prices = sorted(h["sold_price"] for h in use)
        if len(prices) >= 3 and arv_est > prices[-2]:
            arv_est = prices[-2]; base_pp = arv_est / sq; capped = True
    conf = "Low" if (basis != "community" or len(use_pp) < 8) else ("High" if len(ver) >= 2 else "Medium")
    d.update(confidence=conf, comps_n=len(use_pp), comp_scope=("similar size" if use is sim else "all sizes") if basis == "community" else "radius 0.4mi",
             p75_ppsf=p75, p90_ppsf=p90, cap_ppsf=cap, max_ppsf=mx, verified_n=len(ver), arv_basis=basis_txt, arv_capped=capped,
             arv_ppsf=base_pp, arv=arv_est, arv_cons=p75 * sq, arv_stretch=cap * sq)
    A = Assumptions(hoa_monthly=hoa)
    for psf in (40, BASE, 100):
        r = flip(ask, d["arv"], sq, psf, A)
        d[f"roi_{int(psf)}"], d[f"profit_{int(psf)}"] = r["roi"], r["profit"]
    r = flip(ask, d["arv"], sq, BASE, A)
    d["calc"] = {k: r[k] for k in ("rehab", "agent_fee", "carry", "interest", "taxes", "closing", "all_in", "equity", "profit", "roi")}
    d["max_buy"] = maxbuy(d["arv"], sq, BASE, A, H); d["max_buy_cons"] = maxbuy(d["arv_cons"], sq, BASE, A, H); d["max_buy_stretch"] = maxbuy(d["arv_stretch"], sq, BASE, A, H)
    d["max_buy_roof"] = maxbuy(d["arv"], sq, BASE, A, H, ROOF)
    d["roi_roof"] = flip(ask, d["arv"], sq, BASE, A, extra=ROOF)["roi"]
    d["discount_needed"] = max(0.0, 1 - d["max_buy"] / ask)
    rows.append(d)
json.dump(rows, open(OUT, "w"), indent=1, default=str)

ok = [r for r in rows if r["passes_all"] and "arv" in r]
watch = [r for r in rows if set(r["fails"]) == {"dom<30"} and "arv" in r]
print(f"{len(rows)} listings | pass all filters (incl. >=30 days): {sum(r['passes_all'] for r in rows)} with ARV: {len(ok)} | watchlist (only fails <30 days): {len(watch)}")
import collections
print("fail reasons:", dict(collections.Counter(x for r in rows for x in r["fails"])))
print("no comps:", [(r["address"], r["community"]) for r in rows if r["passes_all"] and "arv" not in r])
print(f"\n{'address':26}{'community':18}{'sf':>5}{'ask':>9}{'dom':>4}|{'ARV':>8}{'$/sf':>5}{'basis':>6}|{'ROI@ask':>8}{'max buy':>9}{'disc':>5}|{'+roof':>8}|photo")
for r in sorted(ok, key=lambda r: r["discount_needed"])[:28]:
    print(f"{r['address'][:25]:26}{r['community'][:17]:18}{r['sqft']:>5}{r['ask']:>9,}{r['dom']:>4}|{r['arv']:>8,.0f}{r['arv_ppsf']:>5.0f}{('V' if 'verified' in r['arv_basis'] else ('N' if 'nearby' in r['arv_basis'] else 'C')) + ('*' if r['arv_capped'] else ''):>6}|{r['roi_67']:>8.0%}{r['max_buy']:>9,.0f}{r['discount_needed']:>5.0%}|{r['max_buy_roof']:>8,.0f}|{r['photo_score'] if r['photo_score'] is not None else '-'}")
print("\nWATCHLIST (under 30 days, would otherwise pass):")
for r in sorted(watch, key=lambda r: r["discount_needed"])[:10]:
    print(f"  {r['address'][:25]:26}{r['community'][:17]:18}{r['sqft']:>5} ask {r['ask']:>8,} {r['dom']:>3}d  ROI {r['roi_67']:>5.0%} max buy {r['max_buy']:>8,.0f} ({r['discount_needed']:.0%} off)")
