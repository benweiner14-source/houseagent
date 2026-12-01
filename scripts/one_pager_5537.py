#!/usr/bin/env python3
"""Builds the HTML for the 5537 Parkwalk Circle E one-pager (render to PDF with Playwright)."""
import base64, io, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from PIL import Image
from houseagent.flipcalc import flip, Assumptions

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORK = os.path.join(ROOT, "reports", "_work")
SQ, ASK, HOA, ARV_PSF = 1372, 225000, 896, 248
ARV = ARV_PSF * SQ
A = Assumptions(hoa_monthly=HOA)
DISC = 0.15
OFFER = ASK * (1 - DISC)
MAXOFFER = 184167


def b64(i, w=520):
    im = Image.open(os.path.join(WORK, f"p{i:02d}.jpg")).convert("RGB")
    im.thumbnail((w, w)); buf = io.BytesIO(); im.save(buf, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def usd(x): return f"${x:,.0f}" if x >= 0 else f"(${-x:,.0f})"
def pct(x): return f"{x:.1%}" if x >= 0 else f"({-x:.1%})"


base = flip(OFFER, ARV, SQ, 67, A)
scen = [
    ("Buy at ask", ASK, 67, ARV),
    ("Planned offer (15% off ask)", OFFER, 67, ARV),
    ("Planned offer, $50/sf rehab", OFFER, 50, ARV),
    ("Max offer for 15% ROI", MAXOFFER, 67, ARV),
    ("$200k buy, $50/sf rehab, sell $240/sf", 200000, 50, 240 * SQ),
    ("$178k buy (comp midpoint), $50/sf, sell $240/sf", 178000, 50, 240 * SQ),
]
scen_rows = ""
for n, p, r, v in scen:
    f = flip(p, v, SQ, r, A)
    cls = "g" if f["roi"] >= 0.15 else ("a" if f["roi"] >= 0 else "r")
    scen_rows += f"<tr><td>{n}</td><td class=n>{usd(p)}</td><td class=n>${r}</td><td class=n>{usd(v)}</td><td class=n>{usd(f['profit'])}</td><td class='n {cls}'>{pct(f['roi'])}</td></tr>"


def grid(rehab):
    prices = [175000, 185000, OFFER, 200000, 225000]
    sells = [230, 240, 248, 260]
    h = "<tr><th>Buy \\ Sell $/sf</th>" + "".join(f"<th class=n>${s}</th>" for s in sells) + "</tr>"
    for p in prices:
        h += f"<tr><td>{usd(p)}</td>"
        for s in sells:
            roi = flip(p, s * SQ, SQ, rehab, A)["roi"]
            cls = "g" if roi >= 0.15 else ("a" if roi >= 0 else "r")
            h += f"<td class='n {cls}'>{roi*100:.0f}%</td>"
        h += "</tr>"
    return h


cost = [("Purchase (15% off ask)", OFFER), ("Rehab, $67/sf x 1,372 sf", base["rehab"]), ("Agent fee, 3% of resale", base["agent_fee"]),
        ("Carry: HOA, insurance, utilities (4 mo)", base["carry"]), ("Interest, 70% financed at 11%", base["interest"]),
        ("Property taxes", base["taxes"]), ("Closing costs, buy and sell (3% each)", base["closing"])]
cost_rows = "".join(f"<tr><td>{n}</td><td class=n>{usd(v)}</td></tr>" for n, v in cost)

comps = [
    ("5965 Parkwalk Dr (your comp)", "10/2026", 195000, 1306, "Distressed buy"),
    ("8209 Waterline Dr", "10/2026", 337500, 1431, ""),
    ("8261 Waterline Dr", "06/2026", 355000, 1431, ""),
    ("5558 Parkwalk Cir E", "06/2026", 284250, 1262, ""),
    ("8322 Mooring Cir", "05/2026", 270000, 1331, ""),
    ("5574 Parkwalk Cir E", "04/2026", 341000, 1372, "Same size, same row"),
    ("5943 Parkwalk Cir W", "03/2026", 250000, 1261, ""),
    ("8434 Mooring Cir", "12/2025", 310000, 1331, ""),
    ("5602 Parkwalk Cir E", "10/2025", 250000, 1262, ""),
    ("8339 Mooring Cir (your comp)", "10/2025", 145000, 1314, "Distressed buy, handyman"),
    ("5874 Parkwalk Cir W", "10/2025", 249999, 1296, ""),
    ("8182 Mooring Cir", "07/2025", 209000, 1261, ""),
    ("5799 Parkwalk Cir W", "12/2024", 395313, 1371, "Top sale"),
]
comp_rows = ""
for a, d, p, s, note in comps:
    ps = p / s
    hi = " class=hl" if ps >= 247 else ""
    comp_rows += f"<tr{hi}><td>{a}</td><td>{d}</td><td class=n>{usd(p)}</td><td class=n>{s:,}</td><td class=n>${ps:,.0f}</td><td class=note>{note}</td></tr>"

html = f"""<!doctype html><html><head><meta charset="utf-8"><title>5537 Parkwalk Circle E</title><style>
@page {{ size: Letter; margin: 0.3in; }}
* {{ box-sizing: border-box; }}
body {{ font-family: Arial, Helvetica, sans-serif; font-size: 7.6pt; color: #1b1f24; margin: 0; line-height: 1.25; }}
h1 {{ font-size: 13pt; margin: 0; }} .sub {{ color: #555; font-size: 8pt; margin-top: 1px; }}
h2 {{ font-size: 8.6pt; margin: 0 0 3px; padding-bottom: 2px; border-bottom: 1.5px solid #1f3864; color: #1f3864; text-transform: uppercase; letter-spacing: .3px; }}
.hdr {{ display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 3px solid #1f3864; padding-bottom: 5px; margin-bottom: 6px; }}
.kpis {{ display: flex; gap: 6px; }} .kpi {{ border: 1px solid #c8d0dc; border-radius: 4px; padding: 3px 7px; text-align: center; min-width: 78px; }}
.kpi b {{ display: block; font-size: 11pt; }} .kpi span {{ font-size: 6.6pt; color: #555; text-transform: uppercase; }}
.photos {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin-bottom: 6px; }}
.photos figure {{ margin: 0; }} .photos img {{ width: 100%; height: 0.92in; object-fit: cover; display: block; border-radius: 3px; }}
.photos figcaption {{ font-size: 6.4pt; color: #555; margin-top: 1px; }}
.cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 6px; }}
table {{ width: 100%; border-collapse: collapse; }} td, th {{ padding: 1.3px 3px; border-bottom: 0.5px solid #e1e5ea; text-align: left; vertical-align: top; }}
th {{ font-size: 6.6pt; text-transform: uppercase; color: #555; border-bottom: 1px solid #9aa6b8; }}
.n {{ text-align: right; white-space: nowrap; }} .note {{ color: #555; font-size: 6.6pt; }}
.g {{ background: #d9f2df; }} .a {{ background: #fff2cc; }} .r {{ background: #f8d7da; }} .hl td {{ background: #eef3fb; }}
tr.tot td {{ font-weight: bold; border-top: 1px solid #1f3864; }}
.warn {{ border: 1.5px solid #b42318; background: #fff4f2; border-radius: 4px; padding: 4px 7px; }}
.warn h2 {{ color: #b42318; border-color: #b42318; }} .warn ul {{ margin: 0; padding-left: 12px; }} .warn li {{ margin-bottom: 1.5px; }}
.foot {{ margin-top: 4px; font-size: 6.2pt; color: #666; }} .two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
.mini th, .mini td {{ font-size: 7pt; }}
</style></head><body>
<div class=hdr><div><h1>5537 Parkwalk Circle E, Boynton Beach, FL 33472</h1>
<div class=sub>Flip analysis, 3 bd / 2 ba villa, 1,372 sq ft, built 1984, 55+ community, lake view. Data pulled 2026-11-30. Prepared 2026-12-01.</div></div>
<div class=kpis><div class=kpi><b>{usd(ASK)}</b><span>Ask ($164/sf)</span></div><div class=kpi><b>{usd(ARV)}</b><span>Resale ($248/sf)</span></div>
<div class=kpi><b>{usd(OFFER)}</b><span>Offer, 15% off</span></div><div class=kpi><b class=r style="background:none">{pct(base['roi'])}</b><span>ROI at offer</span></div></div></div>

<div class=photos>
<figure><img src="{b64(0)}"><figcaption>Front</figcaption></figure>
<figure><img src="{b64(1)}"><figcaption>Aerial, lot outlined: end unit of a connected villa row</figcaption></figure>
<figure><img src="{b64(6)}"><figcaption>Kitchen: oak cabinets, black counters, coil range</figcaption></figure>
<figure><img src="{b64(9)}"><figcaption>Bath: brass shower door, small tile</figcaption></figure></div>

<div class=cols><div><h2>The property</h2><table>
<tr><td>Asking price</td><td class=n>{usd(ASK)} ($164/sf)</td></tr>
<tr><td>On market</td><td class=n>192 days (listed 5/23/2026 at $299,900)</td></tr>
<tr><td>Price cuts</td><td class=n>6 cuts to $225,000 (-25%), last on 11/19</td></tr>
<tr><td>HOA</td><td class=n>$896/mo: grounds, insurance, common areas, recreation</td></tr>
<tr><td>Condition (photos, 0 to 10)</td><td class=n>7.5: vacant, dated, tile and carpet; some rooms virtually staged</td></tr>
<tr><td>Roof</td><td class=n>Flat and tile, age not stated in the listing</td></tr>
<tr><td>Sale terms</td><td class=n>Listed as-is; seller pays the assessment in full at closing</td></tr>
<tr><td>Lot</td><td class=n>7,083 sq ft</td></tr></table></div>
<div><h2>The math at your offer (your calculator, 4-month hold)</h2><table>{cost_rows}
<tr class=tot><td>All-in cost</td><td class=n>{usd(base['all_in'])}</td></tr>
<tr><td>Resale value ($248/sf x 1,372 sf)</td><td class=n>{usd(ARV)}</td></tr>
<tr class=tot><td>Profit / cash invested ({usd(base['equity'])})</td><td class=n>{usd(base['profit'])} / {pct(base['roi'])}</td></tr>
<tr><td>Room for error at this offer</td><td class=n>Resale can fall 5.6%, rehab can overrun 18.9%</td></tr>
<tr><td>Max offer for your 15% ROI</td><td class=n>{usd(MAXOFFER)} ($134/sf), 18.1% off ask</td></tr></table></div></div>

<div class=cols><div><h2>Comps: Parkwalk and Moorings sales, last 24 months</h2><table class=mini><tr><th>Address</th><th>Sold</th><th class=n>Price</th><th class=n>Sq ft</th><th class=n>$/sf</th><th></th></tr>{comp_rows}</table>
<div class=foot>Similar-size sales (within 25%): median $225/sf, 75th percentile $248/sf (the resale value used), range $166 to $288/sf. Shaded rows reached the $248/sf resale value.
Active renovated listings, unsold: 5750 Parkwalk Cir E asks $359,900 ($262/sf, 280 days), 5887 Parkwalk Cir W asks $349,000 ($269/sf).
No flip pairs were found in Parkwalk, so the resale value rests on sold prices, not a proven renovated sale.</div></div>
<div><h2>Scenarios</h2><table class=mini><tr><th>Case</th><th class=n>Buy</th><th class=n>Rehab</th><th class=n>Sell</th><th class=n>Profit</th><th class=n>ROI</th></tr>{scen_rows}</table>
<div class=foot>Green is 15% ROI or better, yellow is positive but under 15%, red is a loss.</div>
<h2 style="margin-top:6px">ROI by buy price and sell price per sq ft</h2><div class=two>
<div><div class=note>Rehab $67/sf</div><table class=mini>{grid(67)}</table></div><div><div class=note>Rehab $50/sf</div><table class=mini>{grid(50)}</table></div></div></div></div>

<div class=warn><h2>Confirm before you present</h2><ul>
<li><b>Attached or detached.</b> The listing calls it an "end villa" and the aerial shows it joined to the villa next door. Zillow's own attached flag says no. Your search rule is single-family detached only.</li>
<li><b>Club fees.</b> The listing describes the community as Aberdeen, 55+. The $896 HOA includes recreation facilities. Confirm there is no separate membership fee.</li>
<li><b>Roof and assessment.</b> The roof age is not stated. If it needs replacing, ROI at this offer falls to -9.7% and the max offer to about $145k. Get the assessment amount in writing.</li>
<li><b>Resale value.</b> $248/sf is Parkwalk's 75th percentile of sold prices. Only 3 similar sales reached it, and the two renovated listings above are still unsold at $262 to $269/sf.</li></ul></div>
<div class=foot>Sources: Zillow listing and sold data via Apify (pulled 2026-11-30); flip calculator inputs from the owner's 6518ViaTrento_Flip_Calculator.xlsx (3% agent fee, 3% closing each side, 70% financed at 11%, 4 months, $300/mo insurance and utilities). Photo score is Claude's review against the owner's rubric.</div>
</body></html>"""
out = os.path.join(ROOT, "reports", "5537_Parkwalk_Circle_E_one_pager.html")
open(out, "w", encoding="utf-8").write(html)
print(out, "ROI at offer", base["roi"], "profit", base["profit"])
