#!/usr/bin/env python3
"""Build the Flip Search workbook (.xlsx, live formulas) from data/final_listings.json.
Usage: build_sheet.py out.xlsx
Formula logic mirrors the owner's calculator (6518ViaTrento_Flip_Calculator.xlsx) and houseagent/flipcalc.py.
"""
import csv, json, sys
from datetime import date
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

OUT = sys.argv[1]
rows = json.load(open("data/final_listings.json"))
verified = json.load(open("data/verified_renovated_comps.json"))
ceil = list(csv.DictReader(open("data/flipstudy/community_price_ceilings.csv")))
PULL = date(2026, 11, 30)

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864"); SUB_FILL = PatternFill("solid", fgColor="D9E1F2"); YEL = PatternFill("solid", fgColor="FFF2CC")
f_norm = Font(name=FONT, size=10); f_bold = Font(name=FONT, size=10, bold=True); f_hdr = Font(name=FONT, size=10, bold=True, color="FFFFFF")
f_in = Font(name=FONT, size=10, color="0000FF"); f_title = Font(name=FONT, size=14, bold=True); f_link = Font(name=FONT, size=10, color="1155CC", underline="single")
f_note = Font(name=FONT, size=9, italic=True, color="595959")
thin = Side(style="thin", color="BFBFBF"); BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
USD = '$#,##0;($#,##0);"-"'; PCT = '0.0%;(0.0%);"-"'; NUM = '#,##0'; DEC1 = '0.0'

wb = Workbook()


def esc(s):
    return str(s).replace('"', '""')


def hl(url, label):
    return f'=HYPERLINK("{esc(url)}","{esc(label)}")'


def header(ws, row, labels, widths=None, height=42):
    for i, t in enumerate(labels, 1):
        c = ws.cell(row=row, column=i, value=t); c.font = f_hdr; c.fill = HDR_FILL; c.border = BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[row].height = height
    if widths:
        for i, w in enumerate(widths, 1): ws.column_dimensions[L(i)].width = w


def style_range(ws, r1, r2, ncol, fmts=None, inputs=(), links=()):
    for r in range(r1, r2 + 1):
        for c in range(1, ncol + 1):
            cell = ws.cell(row=r, column=c); cell.font = f_in if c in inputs else (f_link if c in links else f_norm); cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=(c in (ncol,)))
            if fmts and c in fmts: cell.number_format = fmts[c]


# ------------------------------------------------------------------ Assumptions
wa = wb.active; wa.title = "Assumptions"
A = {}  # name -> absolute ref
wa["A1"] = "Flip calculator assumptions"; wa["A1"].font = f_title
wa["A2"] = "Blue cells are inputs you can change. Black cells are formulas. Every other tab reads from this tab."; wa["A2"].font = f_note
header(wa, 3, ["Assumption", "Value", "Source"], [46, 14, 90], 22)
items = [
    ("agent", "Agent fee (% of resale value)", 0.03, PCT, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Agent Fee (%)"),
    ("months", "Carrying months", 4, DEC1, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Carrying Months. Median past flip held about 6.7 months."),
    ("ins", "Insurance and utilities ($ per month)", 300, USD, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Insurance+Utilities Monthly Carry"),
    ("ltc", "Financed share of purchase plus rehab (LTC)", 0.70, PCT, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Financed % of Cost"),
    ("rate", "Annual interest rate", 0.11, PCT, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Annual Interest Rate"),
    ("pcc", "Purchase closing cost (% of purchase price)", 0.03, PCT, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Purchase Closing Cost"),
    ("scc", "Sale closing cost (% of resale value)", 0.03, PCT, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Sale Closing Cost"),
    ("tax", "Property tax (% of purchase price per year)", 0.017, PCT, "Source: implied by the calculator's Property Taxes column (1.7% of purchase per year, times months divided by 12)"),
    ("rb", "Base rehab ($ per sq ft)", 67, USD, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Inputs, Rehab $/sq ft. The Via Trento rehab was about $62 per sq ft."),
    ("rl", "Low rehab ($ per sq ft)", 40, USD, "Source: user-provided range, $40 to $100 per sq ft"),
    ("rh", "High rehab ($ per sq ft)", 100, USD, "Source: user-provided range, $40 to $100 per sq ft"),
    ("hurdle", "Target ROI (profit divided by cash invested)", 0.15, PCT, "Source: user-provided, at least 15% ROI. Same measure as the calculator's Annual ROI column."),
    ("roof", "Roof replacement stress cost ($)", 38000, USD, "Source: user-provided, 6518ViaTrento_Flip_Calculator.xlsx, Stress Test, Roof"),
    ("neg", "Negotiate band: largest discount from ask (%)", 0.15, PCT, "Set by Claude for the verdict labels. Change it to move the cut-off."),
    ("deep", "Deep-discount band: largest discount from ask (%)", 0.30, PCT, "Set by Claude for the verdict labels. Change it to move the cut-off."),
    ("dom", "Minimum days on market", 30, NUM, "Source: user-provided filter, on the market at least 30 days"),
    ("upd", "Photo score at or below this means already updated", 3.5, DEC1, "Set by Claude. Photo scores run 0 to 10; 10 is untouched since the 1990s."),
]
r = 4
for key, label, val, fmt, src in items:
    wa.cell(row=r, column=1, value=label); c = wa.cell(row=r, column=2, value=val); c.number_format = fmt; c.font = f_in
    wa.cell(row=r, column=3, value=src).font = f_note; wa.cell(row=r, column=1).font = f_norm
    for cc in (1, 2, 3): wa.cell(row=r, column=cc).border = BORDER
    A[key] = f"Assumptions!$B${r}"; r += 1
wa.cell(row=r, column=1, value="Data pulled (date)").font = f_norm
c = wa.cell(row=r, column=2, value=PULL); c.number_format = "yyyy-mm-dd"; c.font = f_in
wa.cell(row=r, column=3, value="Source: Zillow listing data via Apify, run 2026-11-30").font = f_note
for cc in (1, 2, 3): wa.cell(row=r, column=cc).border = BORDER
A["pull"] = f"Assumptions!$B${r}"
wa.freeze_panes = "A4"

# ------------------------------------------------------------------ data selection
roofmap = lambda s: ("Original or old" if s.startswith("ORIGINAL") else ("Not mentioned" if s == "not mentioned" else ("Mentioned, unclear" if s.startswith("mentioned") else ("Replaced " + s.split()[-1] if s.split()[-1].isdigit() else "Replaced (year not given)"))))
clean = lambda s: (s or "").replace("—", ",").replace("–", "-")


def notes(d):
    n = []
    if d.get("photo_note"): n.append(clean(d["photo_note"]))
    if d.get("verify_detached"): n.append("Villa on a large lot: confirm it is detached")
    if d.get("arv_capped"): n.append("Resale value held at the 90th percentile or second-highest similar sale")
    if d.get("hoa_src") and d["hoa_src"] != "Zillow": n.append(f"HOA estimated ({d['hoa_src']})")
    if d.get("distress_words"): n.append("Description words: " + d["distress_words"])
    return ". ".join(n)


ranked = [d for d in rows if d["passes_all"] and "arv" in d]
watch = [d for d in rows if set(d["fails"]) == {"dom<30"} and "arv" in d]
excl = [d for d in rows if not d["passes_all"] and set(d["fails"]) != {"dom<30"}]
upd = lambda d: d["photo_score"] is not None and d["photo_score"] <= 3.5
ranked.sort(key=lambda d: (upd(d), d["confidence"] == "Low", d["discount_needed"]))
watch.sort(key=lambda d: d["discount_needed"])
NR, NW = len(ranked), len(watch)

# ------------------------------------------------------------------ Ranked Listings
wr = wb.create_sheet("Ranked Listings")
RH = ["#", "Listing (click to open)", "Community", "City", "Verdict", "Sq ft", "Ask ($)", "Days on market", "Resale value ($ per sq ft)", "Resale value ($)",
      "ROI at ask, base rehab", "Profit at ask, base rehab ($)", "ROI at ask, low rehab", "ROI at ask, high rehab", "Max offer for target ROI ($)", "Discount from ask needed",
      "Roof (from description)", "ROI at ask with roof", "Max offer with roof ($)", "Photo score (0-10)", "Resale confidence", "How resale value was set", "HOA ($ per month)", "Beds / baths", "Year built", "Notes"]
header(wr, 1, RH, [4, 30, 20, 13, 17, 8, 11, 9, 11, 12, 10, 12, 10, 10, 13, 11, 16, 10, 13, 9, 10, 34, 10, 9, 7, 70], 56)
wr["A1"].comment = Comment("Source: Zillow listing data via Apify (maxcopell/zillow-scraper and zillow-detail-scraper), 180 listings, run 2026-11-30. Filters: single-family, west of Military Trail, north of Clint Moore Rd, Turnpike to Hypoluxo Rd, 2,000 sq ft or less, ask $475,000 or less, 30+ days on market, not attached, no country club. Resale values come from sold comps, see the Data Sources tab.", "Claude")
for i, d in enumerate(ranked, 2):
    cr = i  # Calc row
    wr.cell(i, 1, i - 1)
    wr.cell(i, 2, hl(d["url"], d["address"])); wr.cell(i, 3, d["community"].title()); wr.cell(i, 4, d["city"])
    wr.cell(i, 5, f'=IF(AND(ISNUMBER(T{i}),T{i}<={A["upd"]}),"Already updated",IF(U{i}="Low","Resale value unverified",IF(K{i}>={A["hurdle"]},"Works at ask",IF(P{i}<={A["neg"]},"Negotiate",IF(P{i}<={A["deep"]},"Deep discount","Not viable")))))')
    wr.cell(i, 6, d["sqft"]); wr.cell(i, 7, d["ask"]); wr.cell(i, 8, d["dom"])
    wr.cell(i, 9, round(d["arv_ppsf"], 2)); wr.cell(i, 10, f"=F{i}*I{i}")
    wr.cell(i, 11, f"=Calc!P{cr}"); wr.cell(i, 12, f"=Calc!O{cr}"); wr.cell(i, 13, f"=Calc!V{cr}"); wr.cell(i, 14, f"=Calc!AB{cr}")
    wr.cell(i, 15, f"=Calc!AG{cr}"); wr.cell(i, 16, f"=IF(G{i}=0,0,MAX(0,1-O{i}/G{i}))")
    wr.cell(i, 17, roofmap(d["roof"])); wr.cell(i, 18, f"=Calc!AJ{cr}"); wr.cell(i, 19, f"=Calc!AK{cr}")
    wr.cell(i, 20, d["photo_score"] if d["photo_score"] is not None else None); wr.cell(i, 21, d["confidence"])
    wr.cell(i, 22, d["arv_basis"].replace("verified renovated comps", "Verified renovated sales") if d["arv_basis"] else "")
    wr.cell(i, 23, d["hoa"]); wr.cell(i, 24, f'{d["beds"]} / {d["baths"]}'); wr.cell(i, 25, d["year"]); wr.cell(i, 26, notes(d))
style_range(wr, 2, NR + 1, len(RH), {6: NUM, 7: USD, 8: NUM, 9: USD, 10: USD, 11: PCT, 12: USD, 13: PCT, 14: PCT, 15: USD, 16: PCT, 18: PCT, 19: USD, 20: DEC1, 23: USD, 25: "0"}, inputs=(7, 9, 23, 20), links=(2,))
wr.freeze_panes = "C2"; wr.auto_filter.ref = f"A1:{L(len(RH))}{NR + 1}"

# ------------------------------------------------------------------ Watchlist
ww = wb.create_sheet("Watchlist")
WH = ["#", "Listing (click to open)", "Community", "City", "Verdict", "Sq ft", "Ask ($)", "Days on market", "Days until 30 on market", "Date it reaches 30 days", "Resale value ($ per sq ft)", "Resale value ($)",
      "ROI at ask, base rehab", "Profit at ask, base rehab ($)", "Max offer for target ROI ($)", "Discount from ask needed", "Roof (from description)", "Photo score (0-10)", "Resale confidence", "HOA ($ per month)", "Notes"]
header(ww, 1, WH, [4, 30, 20, 13, 17, 8, 11, 9, 10, 12, 11, 12, 10, 12, 13, 11, 16, 9, 10, 10, 70], 56)
ww["A1"].comment = Comment("Source: Zillow listing data via Apify, run 2026-11-30. These listings pass every filter except the 30-day minimum.", "Claude")
for j, d in enumerate(watch, 2):
    cr = NR + j  # Calc row (Calc row 2.. NR+1 = ranked, then watch)
    ww.cell(j, 1, j - 1); ww.cell(j, 2, hl(d["url"], d["address"])); ww.cell(j, 3, d["community"].title()); ww.cell(j, 4, d["city"])
    ww.cell(j, 5, f'=IF(AND(ISNUMBER(R{j}),R{j}<={A["upd"]}),"Already updated",IF(S{j}="Low","Resale value unverified",IF(M{j}>={A["hurdle"]},"Works at ask",IF(P{j}<={A["neg"]},"Negotiate",IF(P{j}<={A["deep"]},"Deep discount","Not viable")))))')
    ww.cell(j, 6, d["sqft"]); ww.cell(j, 7, d["ask"]); ww.cell(j, 8, d["dom"])
    ww.cell(j, 9, f"=MAX(0,{A['dom']}-H{j})"); ww.cell(j, 10, f"={A['pull']}+I{j}")
    ww.cell(j, 11, round(d["arv_ppsf"], 2)); ww.cell(j, 12, f"=F{j}*K{j}")
    ww.cell(j, 13, f"=Calc!P{cr}"); ww.cell(j, 14, f"=Calc!O{cr}"); ww.cell(j, 15, f"=Calc!AG{cr}"); ww.cell(j, 16, f"=IF(G{j}=0,0,MAX(0,1-O{j}/G{j}))")
    ww.cell(j, 17, roofmap(d["roof"])); ww.cell(j, 18, d["photo_score"]); ww.cell(j, 19, d["confidence"]); ww.cell(j, 20, d["hoa"]); ww.cell(j, 21, notes(d))
style_range(ww, 2, NW + 1, len(WH), {6: NUM, 7: USD, 8: NUM, 9: NUM, 10: "yyyy-mm-dd", 11: USD, 12: USD, 13: PCT, 14: USD, 15: USD, 16: PCT, 18: DEC1, 20: USD}, inputs=(7, 11, 20, 18), links=(2,))
ww.freeze_panes = "C2"; ww.auto_filter.ref = f"A1:{L(len(WH))}{NW + 1}"

# ------------------------------------------------------------------ Calc (the owner's calculator, one row per listing)
wc = wb.create_sheet("Calc")
CH = ["Listing", "List", "Sq ft", "Ask ($)", "Resale value ($)", "HOA ($ per month)", "Agent fee ($)", "Carry, non-interest ($)", "Property taxes ($)", "Closing costs ($)",
      "Base rehab ($)", "Base interest ($)", "Base all-in ($)", "Base cash invested ($)", "Base profit ($)", "Base ROI",
      "Low rehab ($)", "Low interest ($)", "Low all-in ($)", "Low cash invested ($)", "Low profit ($)", "Low ROI",
      "High rehab ($)", "High interest ($)", "High all-in ($)", "High cash invested ($)", "High profit ($)", "High ROI",
      "Offer helper: profit with zero purchase price ($)", "Offer helper: cash with zero purchase price ($)", "Offer helper: cost per $1 of purchase", "Offer helper: cash per $1 of purchase",
      "Max offer for target ROI ($)", "Profit at ask with roof ($)", "Cash at ask with roof ($)", "ROI at ask with roof", "Max offer with roof ($)"]
# column map: A..AK. note: the Ranked sheet refs P (base ROI), O (base profit), V (low ROI), AB (high ROI), AG (max offer), AJ (roof ROI), AK (roof max offer)
header(wc, 1, CH, [30, 10, 8, 11, 12, 9, 10, 11, 10, 10, 11, 11, 12, 12, 11, 9, 11, 11, 12, 12, 11, 9, 11, 11, 12, 12, 11, 9, 14, 14, 11, 11, 13, 13, 13, 10, 13], 70)
wc["A1"].comment = Comment("Formulas follow the user's calculator (6518ViaTrento_Flip_Calculator.xlsx). Cash invested = (1 - LTC) x purchase + rehab + purchase closing + agent fee + carry + taxes, as in the original Equity All-in column. Inputs come from the Ranked Listings and Watchlist tabs and from Assumptions.", "Claude")
a = A
total = NR + NW
for k in range(total):
    r = 2 + k
    if k < NR: src, sr = "'Ranked Listings'", 2 + k; cols = dict(name="B", sf="F", ask="G", arv="J", hoa="W"); grp = "Ranked"
    else: src, sr = "Watchlist", 2 + (k - NR); cols = dict(name="B", sf="F", ask="G", arv="L", hoa="T"); grp = "Watchlist"
    wc.cell(r, 1, f"={src}!{cols['name']}{sr}"); wc.cell(r, 2, grp)
    wc.cell(r, 3, f"={src}!{cols['sf']}{sr}"); wc.cell(r, 4, f"={src}!{cols['ask']}{sr}"); wc.cell(r, 5, f"={src}!{cols['arv']}{sr}"); wc.cell(r, 6, f"={src}!{cols['hoa']}{sr}")
    wc.cell(r, 7, f"=E{r}*{a['agent']}"); wc.cell(r, 8, f"=(F{r}+{a['ins']})*{a['months']}")
    wc.cell(r, 9, f"=D{r}*{a['tax']}*{a['months']}/12"); wc.cell(r, 10, f"=D{r}*{a['pcc']}+E{r}*{a['scc']}")
    for base, rk in ((11, "rb"), (17, "rl"), (23, "rh")):
        R_, I_, AI, CA, PR, RO = (L(base + n) for n in range(6))
        wc.cell(r, base, f"=C{r}*{a[rk]}")
        wc.cell(r, base + 1, f"={a['ltc']}*(D{r}+{R_}{r})*{a['rate']}/12*{a['months']}")
        wc.cell(r, base + 2, f"=D{r}+{R_}{r}+G{r}+H{r}+{I_}{r}+I{r}+J{r}")
        wc.cell(r, base + 3, f"=(1-{a['ltc']})*D{r}+{R_}{r}+D{r}*{a['pcc']}+G{r}+H{r}+I{r}")
        wc.cell(r, base + 4, f"=E{r}-{AI}{r}")
        wc.cell(r, base + 5, f"=IF({CA}{r}=0,0,{PR}{r}/{CA}{r})")
    wc.cell(r, 29, f"=E{r}-K{r}-G{r}-H{r}-{a['ltc']}*K{r}*{a['rate']}/12*{a['months']}-E{r}*{a['scc']}")
    wc.cell(r, 30, f"=K{r}+G{r}+H{r}")
    wc.cell(r, 31, f"=1+{a['ltc']}*{a['rate']}/12*{a['months']}+{a['tax']}*{a['months']}/12+{a['pcc']}")
    wc.cell(r, 32, f"=(1-{a['ltc']})+{a['pcc']}+{a['tax']}*{a['months']}/12")
    wc.cell(r, 33, f"=(AC{r}-{a['hurdle']}*AD{r})/({a['hurdle']}*AF{r}+AE{r})")
    wc.cell(r, 34, f"=O{r}-{a['roof']}"); wc.cell(r, 35, f"=N{r}+{a['roof']}"); wc.cell(r, 36, f"=IF(AI{r}=0,0,AH{r}/AI{r})")
    wc.cell(r, 37, f"=(AC{r}-{a['roof']}-{a['hurdle']}*(AD{r}+{a['roof']}))/({a['hurdle']}*AF{r}+AE{r})")
fm = {3: NUM, 4: USD, 5: USD, 6: USD}
for c in list(range(7, 16)) + list(range(17, 22)) + list(range(23, 28)) + [29, 30, 33, 34, 35, 37]: fm[c] = USD
for c in (16, 22, 28, 36): fm[c] = PCT
for c in (31, 32): fm[c] = "0.0000"
style_range(wc, 2, total + 1, len(CH), fm)
wc.freeze_panes = "B2"

# ------------------------------------------------------------------ Live Calculator
wl = wb.create_sheet("Live Calculator")
wl["A1"] = "Live flip calculator"; wl["A1"].font = f_title
wl["A2"] = "Change the blue cells. Percentages, rates and months come from the Assumptions tab. Layout follows your calculator."; wl["A2"].font = f_note
top = ranked[0]
lab = [("Property", None), ("Sq ft", top["sqft"]), ("Purchase price ($)", top["ask"]), ("Resale value ($)", round(top["arv"])), ("Rehab ($ per sq ft)", f"={A['rb']}"),
       ("Rehab total override ($, leave blank to use $ per sq ft)", None), ("HOA ($ per month)", top["hoa"]), ("Carrying months", f"={A['months']}"), ("Extra one-off cost, such as a roof ($)", 0)]
wl["A4"] = "Inputs"; wl["A4"].font = f_bold
for n, (lbl, v) in enumerate(lab):
    rr = 5 + n; wl.cell(rr, 1, lbl).font = f_norm
    if n == 0: wl.cell(rr, 2, hl(top["url"], top["address"])).font = f_link
    else:
        c = wl.cell(rr, 2, v); c.font = f_in
        c.number_format = {1: NUM, 2: USD, 3: USD, 4: USD, 5: USD, 6: USD, 7: DEC1, 8: USD}[n]
    wl.cell(rr, 1).border = BORDER; wl.cell(rr, 2).border = BORDER
# rows: B5 name, B6 sqft, B7 purchase, B8 resale, B9 rehab psf, B10 override, B11 hoa, B12 months, B13 extra
wl["A15"] = "Results"; wl["A15"].font = f_bold
res = [("Rehab total ($)", "=IF(B10=\"\",B6*B9,B10)", USD), ("Agent fee ($)", f"=B8*{A['agent']}", USD), ("Carry, non-interest ($)", f"=(B11+{A['ins']})*B12", USD),
       ("Interest carry ($)", f"={A['ltc']}*(B7+B16)*{A['rate']}/12*B12", USD), ("Property taxes ($)", f"=B7*{A['tax']}*B12/12", USD),
       ("Closing costs, purchase and sale ($)", f"=B7*{A['pcc']}+B8*{A['scc']}", USD), ("All-in cost ($)", "=B7+B16+B17+B18+B19+B20+B21+B13", USD),
       ("Cash invested ($)", f"=(1-{A['ltc']})*B7+B16+B7*{A['pcc']}+B17+B18+B20+B13", USD), ("Profit ($)", "=B8-B22", USD),
       ("ROI (profit divided by cash invested)", "=IF(B23=0,0,B24/B23)", PCT), ("Annualized ROI", "=B25*12/B12", PCT),
       ("Target ROI", f"={A['hurdle']}", PCT), ("Meets target?", '=IF(B25>=B27,"Yes","No")', None)]
for n, (lbl, f, fmt) in enumerate(res):
    rr = 16 + n; wl.cell(rr, 1, lbl).font = f_norm; c = wl.cell(rr, 2, f); c.font = f_norm
    if fmt: c.number_format = fmt
    wl.cell(rr, 1).border = BORDER; c.border = BORDER
wl["A30"] = "Highest purchase price that still meets the target ROI ($)"; wl["A30"].font = f_bold
wl["B30"] = (f"=((B8-B16-B17-B18-{A['ltc']}*B16*{A['rate']}/12*B12-B8*{A['scc']}-B13)-{A['hurdle']}*(B16+B17+B18+B13))"
             f"/({A['hurdle']}*((1-{A['ltc']})+{A['pcc']}+{A['tax']}*B12/12)+1+{A['ltc']}*{A['rate']}/12*B12+{A['tax']}*B12/12+{A['pcc']})")
wl["B30"].number_format = USD; wl["B30"].font = f_bold; wl["B30"].fill = YEL
# benchmark block
wl["D4"] = "Benchmark: 6518 Via Trento, actual flip"; wl["D4"].font = f_bold
bm = [("Sq ft", 1951, NUM), ("Purchase price ($)", 340000, USD), ("Sale price ($)", 590000, USD), ("Rehab total ($, reported by owner)", 120000, USD), ("HOA ($ per month)", 640, USD), ("Months held", 5, DEC1)]
for n, (lbl, v, fmt) in enumerate(bm):
    rr = 5 + n; wl.cell(rr, 4, lbl).font = f_norm; c = wl.cell(rr, 5, v); c.font = f_in; c.number_format = fmt
    wl.cell(rr, 4).border = BORDER; c.border = BORDER
wl["D12"] = "Profit ($)"; wl["E12"] = (f"=E7-(E6+E8+E7*{A['agent']}+(E9+{A['ins']})*E10+{A['ltc']}*(E6+E8)*{A['rate']}/12*E10+E6*{A['tax']}*E10/12+E6*{A['pcc']}+E7*{A['scc']})")
wl["D13"] = "Cash invested ($)"; wl["E13"] = f"=(1-{A['ltc']})*E6+E8+E6*{A['pcc']}+E7*{A['agent']}+(E9+{A['ins']})*E10+E6*{A['tax']}*E10/12"
wl["D14"] = "ROI"; wl["E14"] = "=IF(E13=0,0,E12/E13)"
for rr in (12, 13, 14):
    wl.cell(rr, 4).font = f_norm; wl.cell(rr, 5).font = f_norm; wl.cell(rr, 5).number_format = PCT if rr == 14 else USD
    wl.cell(rr, 4).border = BORDER; wl.cell(rr, 5).border = BORDER
wl["D15"] = "Check: Via Trento run through the calculator gives about 24% at 5 months."; wl["D15"].font = f_note
# scenario grid
wl["A33"] = "Scenario grid: purchase price against resale value (profit and ROI include agent, carry, interest, taxes and closing)"; wl["A33"].font = f_bold
GH = ["Purchase ($)", "Resale value ($)", "Rehab ($)", "Agent fee ($)", "Carry ($)", "Interest ($)", "Property taxes ($)", "Closing ($)", "All-in ($)", "Cash invested ($)", "Profit ($)", "ROI", "Annualized ROI"]
for i, t in enumerate(GH, 1):
    c = wl.cell(34, i, t); c.font = f_hdr; c.fill = HDR_FILL; c.border = BORDER; c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
wl.row_dimensions[34].height = 32
wl["O33"] = "Purchase steps (share of the purchase price above)"; wl["O33"].font = f_bold
for n, v in enumerate([1.0, 0.95, 0.90, 0.85, 0.80]):
    c = wl.cell(34 + n, 15, v); c.font = f_in; c.number_format = "0%"; wl.cell(34 + n, 15).border = BORDER
wl["Q33"] = "Resale cases"; wl["Q33"].font = f_bold
cases = [("Conservative (75th percentile)", round(top["arv_cons"])), ("Base", round(top["arv"])), ("Stretch (second-highest similar sale)", round(top["arv_stretch"]))]
for n, (nm, v) in enumerate(cases):
    wl.cell(34 + n, 17, nm).font = f_norm; c = wl.cell(34 + n, 18, v); c.font = f_in; c.number_format = USD
row = 35
for pi in range(5):
    for ci in range(3):
        wl.cell(row, 1, f"=$B$7*$O${34 + pi}"); wl.cell(row, 2, f"=$R${34 + ci}"); wl.cell(row, 3, "=$B$16")
        wl.cell(row, 4, f"=B{row}*{A['agent']}"); wl.cell(row, 5, "=$B$18")
        wl.cell(row, 6, f"={A['ltc']}*(A{row}+C{row})*{A['rate']}/12*$B$12"); wl.cell(row, 7, f"=A{row}*{A['tax']}*$B$12/12")
        wl.cell(row, 8, f"=A{row}*{A['pcc']}+B{row}*{A['scc']}"); wl.cell(row, 9, f"=A{row}+C{row}+D{row}+E{row}+F{row}+G{row}+H{row}+$B$13")
        wl.cell(row, 10, f"=(1-{A['ltc']})*A{row}+C{row}+A{row}*{A['pcc']}+D{row}+E{row}+G{row}+$B$13")
        wl.cell(row, 11, f"=B{row}-I{row}"); wl.cell(row, 12, f"=IF(J{row}=0,0,K{row}/J{row})"); wl.cell(row, 13, f"=L{row}*12/$B$12")
        for c in range(1, 14):
            cell = wl.cell(row, c); cell.font = f_norm; cell.border = BORDER; cell.number_format = PCT if c in (12, 13) else USD
        row += 1
for col, w in zip("ABCDEFGHIJKLMNOPQR", [48, 18, 13, 34, 14, 13, 13, 13, 13, 14, 13, 9, 11, 3, 16, 3, 34, 13]): wl.column_dimensions[col].width = w

# ------------------------------------------------------------------ Verified Comps
wv = wb.create_sheet("Verified Comps")
VH = ["Address (click to open)", "Community", "Sq ft", "Sold price ($)", "Sold date", "Sold $ per sq ft", "Type", "Verified by", "Note"]
header(wv, 1, VH, [30, 18, 8, 13, 11, 11, 18, 22, 80], 34)
wv["A1"].comment = Comment("Source: Zillow sold listings via Apify. Condition confirmed from listing photos by the owner (two rows) and by Claude (the rest). Flip rows show the earlier purchase in the note.", "Claude")
for i, v in enumerate(verified, 2):
    typ = "Owner-renovated resale" if "Not a flip" in v["note"] else "Flip"
    wv.cell(i, 1, hl(v["url"], v["address"])); wv.cell(i, 2, v["community"].title()); wv.cell(i, 3, v["sqft"]); wv.cell(i, 4, v["sold_price"])
    wv.cell(i, 5, date.fromisoformat(v["sold_date"])); wv.cell(i, 6, f"=D{i}/C{i}"); wv.cell(i, 7, typ); wv.cell(i, 8, v["verified_by"].replace("claude (photo review)", "Claude, photo review").replace("owner (photo review)", "Owner, photo review"))
    wv.cell(i, 9, clean(v["note"]))
style_range(wv, 2, len(verified) + 1, len(VH), {3: NUM, 4: USD, 5: "yyyy-mm-dd", 6: USD}, links=(1,))
wv.freeze_panes = "B2"

# ------------------------------------------------------------------ Community Ceilings
wk = wb.create_sheet("Community Ceilings")
KH = ["Community", "Sales in 24 months", "Median sq ft", "Median price ($)", "90th percentile price ($)", "Highest price ($)", "Median $ per sq ft", "90th percentile $ per sq ft", "Highest $ per sq ft", "Verified renovated sales", "Highest $ per sq ft sale (click to open)"]
header(wk, 1, KH, [32, 10, 9, 13, 14, 13, 10, 13, 11, 12, 52], 48)
wk["A1"].comment = Comment("Source: Zillow sold listings via Apify, homes of 2,000 sq ft or less sold in the last 24 months (4,450 sold listings found, 2,158 with full histories), communities with at least 8 sales. Plat names were mapped to community names with street evidence, see the Data Sources tab.", "Claude")
for i, c_ in enumerate(ceil, 2):
    label = f'{c_["top_sale"]}'
    wk.cell(i, 1, c_["community"].title()); wk.cell(i, 2, int(c_["sales"])); wk.cell(i, 3, int(c_["median_sf"])); wk.cell(i, 4, int(c_["median_price"]))
    wk.cell(i, 5, int(c_["p90_price"])); wk.cell(i, 6, int(c_["max_price"])); wk.cell(i, 7, int(c_["median_ppsf"])); wk.cell(i, 8, int(c_["p90_ppsf"])); wk.cell(i, 9, int(c_["max_ppsf"]))
    wk.cell(i, 10, f"=COUNTIF('Verified Comps'!$B$2:$B${len(verified) + 1},A{i})"); wk.cell(i, 11, hl(c_["top_url"], label))
style_range(wk, 2, len(ceil) + 1, len(KH), {2: NUM, 3: NUM, 4: USD, 5: USD, 6: USD, 7: USD, 8: USD, 9: USD, 10: NUM}, links=(11,))
wk.freeze_panes = "B2"; wk.auto_filter.ref = f"A1:{L(len(KH))}{len(ceil) + 1}"

# ------------------------------------------------------------------ Excluded
we = wb.create_sheet("Excluded")
EH = ["Listing (click to open)", "Community", "City", "Sq ft", "Ask ($)", "Days on market", "Why it was excluded"]
header(we, 1, EH, [30, 22, 14, 8, 11, 9, 70], 34)
we["A1"].comment = Comment("Source: Zillow listing data via Apify, run 2026-11-30. Listings that failed a filter other than the 30-day minimum.", "Claude")
why = {"attached/unit": "Attached or unit (villa, duplex, townhome or condo-style)", "country-club?": "Country club or golf language in the listing", "dom<30": "Under 30 days on market", "price": "Ask above $475,000", "sqft": "Over 2,000 sq ft", "outside-area": "Outside the search area"}
for i, d in enumerate(sorted(excl, key=lambda d: d["community"]), 2):
    we.cell(i, 1, hl(d["url"], d["address"])); we.cell(i, 2, d["community"].title()); we.cell(i, 3, d["city"]); we.cell(i, 4, d["sqft"]); we.cell(i, 5, d["ask"]); we.cell(i, 6, d["dom"])
    we.cell(i, 7, "; ".join(why.get(x, x) for x in d["fails"]))
style_range(we, 2, len(excl) + 1, len(EH), {4: NUM, 5: USD, 6: NUM}, links=(1,))
we.freeze_panes = "B2"; we.auto_filter.ref = f"A1:G{len(excl) + 1}"

# ------------------------------------------------------------------ Summary (first tab)
ws = wb.create_sheet("Summary", 0)
ws["A1"] = f"Fixer search results, pulled {PULL.isoformat()}"; ws["A1"].font = f_title
ws["A2"] = "Area: west of Military Trail, Turnpike to Hypoluxo Rd, north of Clint Moore Rd. Single-family, 2,000 sq ft or less, ask up to $475,000, not attached, no country clubs."; ws["A2"].font = f_note
ws["A3"] = "Blue = input you can change. Black = formula. Links in the first column of each table open the Zillow listing."; ws["A3"].font = f_note
cnt = [("Listings found and fully reviewed", 180, None), ("Pass every filter (30+ days on market)", f"=COUNTA('Ranked Listings'!B2:B{NR + 1})", None),
       ("Pass every filter except days on market (see Watchlist)", f"=COUNTA(Watchlist!B2:B{NW + 1})", None),
       ("Works at asking price", f"=COUNTIF('Ranked Listings'!E2:E{NR + 1},\"Works at ask\")", None),
       ("Negotiate (within the first discount band)", f"=COUNTIF('Ranked Listings'!E2:E{NR + 1},\"Negotiate\")", None),
       ("Deep discount (within the second band)", f"=COUNTIF('Ranked Listings'!E2:E{NR + 1},\"Deep discount\")", None),
       ("Not viable at any realistic offer", f"=COUNTIF('Ranked Listings'!E2:E{NR + 1},\"Not viable\")", None),
       ("Already updated (skip)", f"=COUNTIF('Ranked Listings'!E2:E{NR + 1},\"Already updated\")", None),
       ("Resale value unverified (few or no comps)", f"=COUNTIF('Ranked Listings'!E2:E{NR + 1},\"Resale value unverified\")", None)]
ws["A5"] = "Counts"; ws["A5"].font = f_bold
for n, (lbl, v, _) in enumerate(cnt):
    rr = 6 + n; ws.cell(rr, 1, lbl).font = f_norm; c = ws.cell(rr, 2, v); c.font = f_in if n == 0 else f_norm; c.number_format = NUM
    ws.cell(rr, 1).border = BORDER; c.border = BORDER
r0 = 6 + len(cnt) + 1
ws.cell(r0, 1, "Top candidates: discount needed 30% or less, not already updated, resale value verified. Rows do not re-sort if you change inputs.").font = f_bold
SH = ["Listing (click to open)", "Community", "Ask ($)", "Resale value ($)", "Max offer for target ROI ($)", "Discount needed", "Max offer with roof ($)", "Photo score", "Roof", "Verdict"]
for i, t in enumerate(SH, 1):
    c = ws.cell(r0 + 1, i, t); c.font = f_hdr; c.fill = HDR_FILL; c.border = BORDER; c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
ws.row_dimensions[r0 + 1].height = 34
picks = [(i + 2) for i, d in enumerate(ranked) if not upd(d) and d["confidence"] != "Low" and d["discount_needed"] <= 0.30][:8]
for n, pr_ in enumerate(picks):
    rr = r0 + 2 + n
    for ci, (col, fmt) in enumerate([("B", None), ("C", None), ("G", USD), ("J", USD), ("O", USD), ("P", PCT), ("S", USD), ("T", DEC1), ("Q", None), ("E", None)], 1):
        c = ws.cell(rr, ci, (f"=IF('Ranked Listings'!{col}{pr_}=\"\",\"Not reviewed\",'Ranked Listings'!{col}{pr_})" if col == "T" else f"='Ranked Listings'!{col}{pr_}")); c.font = f_link if ci == 1 else f_norm; c.border = BORDER
        if fmt: c.number_format = fmt
for col, w in zip("ABCDEFGHIJ", [58, 20, 12, 14, 15, 11, 14, 9, 16, 20]): ws.column_dimensions[col].width = w

# ------------------------------------------------------------------ Data Sources (last)
wd = wb.create_sheet("Data Sources")
DH = ["Written to", "Source", "Object", "Obtained via", "Request", "Parameters", "Run at", "Row count", "Changes after retrieval", "Notes"]
header(wd, 1, DH, [26, 24, 34, 24, 50, 46, 14, 10, 46, 60], 30)
ds = [
 ("Ranked Listings, Watchlist, Excluded", "Zillow", "Active listings and listing details", "Apify actors maxcopell/zillow-scraper and maxcopell/zillow-detail-scraper", "Active single-family listings in the search area, with descriptions, photos and HOA", "Box west -80.1750 to east -80.1150, south 26.4086 to north 26.5720; ask up to $475,000; up to 2,000 sq ft; for sale, FSBO and bank-owned", "2026-11-30", 180, "Filtered by geofence along Military Trail and the Turnpike, single-family type, attached-home and country-club detection", "184 search results, 180 with details. Photo scores are Claude's review of listing photos against the owner's rubric."),
 ("Community Ceilings, Verified Comps, resale values", "Zillow", "Sold listings, last 24 months", "Apify actors maxcopell/zillow-scraper and maxcopell/zillow-detail-scraper", "Sold single-family homes with sale histories", "Same box; sold within 24 months of 2026-11-30; 2,000 sq ft or less for histories", "2026-11-30", 2158, "Plat names mapped to community names through aliases and street evidence (Huntington Walk counts as Villa Borghese)", "4,450 sold listings found, 4,002 inside the area. Resale value per listing: 75th percentile $/sq ft of similar-size sales, or the median of verified renovated sales when two or more exist, never above the 90th percentile and never above the second-highest similar sale."),
 ("Assumptions", "Owner's calculator", "6518ViaTrento_Flip_Calculator.xlsx", "Read from Google Drive", "Cost inputs and formulas", "n/a", "2026-11-30", 1, "Formulas re-created in this workbook", "The calculator's example row was reproduced exactly: profit $105,947.93 and ROI 40.96% for purchase $315,000, resale $615,000, 1,951 sq ft."),
 ("Verified Comps", "Owner and Claude", "Listing photos", "Reviewed by eye", "Confirm whether each sale was renovated", "n/a", "2026-11-30", len(verified), "None", "6847 Viale Elizabeth and 6615 Via Roma were confirmed renovated by the owner."),
]
for i, rowv in enumerate(ds, 2):
    for j, v in enumerate(rowv, 1):
        c = wd.cell(i, j, v); c.font = f_norm; c.alignment = Alignment(wrap_text=True, vertical="top"); c.border = BORDER
wd.freeze_panes = "A2"

wb.save(OUT)
print("saved", OUT, "| ranked", NR, "watch", NW, "excluded", len(excl), "| ceilings", len(ceil), "| verified", len(verified))
