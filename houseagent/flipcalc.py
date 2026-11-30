"""Flip calculator that mirrors the owner's spreadsheet (6518ViaTrento_Flip_Calculator.xlsx).

Formulas were reverse-engineered from the sheet and verified against its example row
(purchase $315,000, ARV $615,000, 1,951 sf, $67/sf rehab -> profit $105,947.93).
"""
from dataclasses import dataclass


@dataclass
class Assumptions:
    agent_fee_pct: float = 3.0
    months: float = 4.0
    hoa_monthly: float = 640.0
    insurance_utilities_monthly: float = 300.0
    ltc_pct: float = 70.0
    annual_interest_pct: float = 11.0
    purchase_closing_pct: float = 3.0
    sale_closing_pct: float = 3.0
    property_tax_annual_pct: float = 1.7   # implied by the sheet: taxes = 1.7%/yr of purchase * months/12


def flip(purchase, arv, sqft, rehab_psf, a=None, rehab_total=None, extra=0.0):
    """Returns the sheet's columns. `extra` = additional one-off cost (e.g. roof)."""
    a = a or Assumptions()
    rehab = rehab_total if rehab_total is not None else sqft * rehab_psf
    agent = arv * a.agent_fee_pct / 100
    carry = (a.hoa_monthly + a.insurance_utilities_monthly) * a.months
    interest = (a.ltc_pct / 100) * (purchase + rehab) * (a.annual_interest_pct / 100 / 12) * a.months
    taxes = purchase * a.property_tax_annual_pct / 100 * a.months / 12
    closing = purchase * a.purchase_closing_pct / 100 + arv * a.sale_closing_pct / 100
    all_in = purchase + rehab + agent + carry + interest + taxes + closing + extra
    profit = arv - all_in
    # cash invested per the sheet: (1-LTC)*purchase + 100% rehab + purchase closing + agent fee + carry + taxes (+extra); interest excluded
    equity = ((1 - a.ltc_pct / 100) * purchase + rehab + purchase * a.purchase_closing_pct / 100
              + agent + carry + taxes + extra)
    roi = profit / equity if equity else 0.0
    return dict(purchase=purchase, arv=arv, rehab=rehab, agent_fee=agent, carry=carry, interest=interest, taxes=taxes,
                closing=closing, all_in=all_in, equity=equity, profit=profit, roi=roi,
                annualized_roi=roi * 12 / a.months)


def max_purchase(arv, sqft, rehab_psf, target_profit, a=None, extra=0.0):
    """Highest purchase price that still leaves `target_profit` (closed form; the sheet is linear in purchase)."""
    a = a or Assumptions()
    rehab = sqft * rehab_psf
    fixed = (rehab + arv * a.agent_fee_pct / 100 + (a.hoa_monthly + a.insurance_utilities_monthly) * a.months
             + (a.ltc_pct / 100) * rehab * (a.annual_interest_pct / 100 / 12) * a.months
             + arv * a.sale_closing_pct / 100 + extra)
    per_dollar = (1 + (a.ltc_pct / 100) * (a.annual_interest_pct / 100 / 12) * a.months
                  + a.property_tax_annual_pct / 100 * a.months / 12 + a.purchase_closing_pct / 100)
    return (arv - fixed - target_profit) / per_dollar


if __name__ == "__main__":
    r = flip(315000, 615000, 1951, 67)
    for k, v in r.items():
        print(f"{k:16}{v:>16,.4f}" if k.endswith("roi") else f"{k:16}{v:>16,.2f}")
    exp = dict(rehab=130717.00, agent_fee=18450.00, carry=3760.00, interest=11440.07, taxes=1785.00, closing=27900.00,
               all_in=509052.07, equity=258662.00, profit=105947.93)
    bad = {k: (round(r[k], 2), v) for k, v in exp.items() if abs(r[k] - v) > 0.02}
    print("MATCHES SHEET" if not bad else f"MISMATCH {bad}")
    print("roi %.2f%% (sheet 40.96%%), annualized %.2f%% (sheet 122.88%%)" % (r["roi"] * 100, r["annualized_roi"] * 100))
    s = flip(310000, 585000, 1951, 67, rehab_total=130717 * 1.1, extra=38000)
    print("stress (rehab+10%%, roof $38k) profit %.2f (sheet 32,296.23; sheet reuses the $300k row's interest/taxes)" % s["profit"])
