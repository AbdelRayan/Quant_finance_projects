"""Synthetic demo panel: 15 FICTIONAL companies, 2013-2018, two with planted manipulation.

Used to test the pipeline and draw the explainer figures offline (the SEC and Wirecard sources
are blocked in the cloud). Nothing here is a real company.

* HVP  Halvard Pay          payments, Wirecard-like: receivables balloon, profit not backed by cash,
                            "other assets" (partner prepayments) grow, management praises cash generation.
* BRTA Brightline Apparel   channel stuffing from 2017: shipments pushed to distributors, DSO and
                            inventory days rise, margin slips, management says "healthy channel".
* NGF  Northgate Foods      clean control company that also gets an MD&A text (should "pass").
* 12 more clean peers with random but steady numbers.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
YEARS = list(range(2013, 2019))
rng = np.random.default_rng(88)

PEERS = [  # ticker, name, sector, altman model, revenue 2013 (m), growth, gross margin, inventory?
    ("NGF", "Northgate Foods", "Food", "Z", 4200, 0.04, 0.34, True),
    ("CRSP", "Crestpoint Payments", "Payments", "Z''", 900, 0.14, 0.62, False),
    ("TLNX", "Talonex Processing", "Payments", "Z''", 2600, 0.09, 0.55, False),
    ("MERI", "Meridian Card Services", "Payments", "Z''", 1500, 0.11, 0.58, False),
    ("QVPY", "Quiver Pay", "Payments", "Z''", 400, 0.22, 0.48, False),
    ("ASHW", "Ashworth Outdoor", "Apparel", "Z", 2100, 0.07, 0.46, True),
    ("LMNA", "Lumen Athletic", "Apparel", "Z", 1300, 0.12, 0.52, True),
    ("ORVL", "Orval Brands", "Food", "Z", 6100, 0.02, 0.31, True),
    ("KSTR", "Kestrel Industrial", "Industrial", "Z", 8800, 0.03, 0.29, True),
    ("VNTA", "Vantara Devices", "Hardware", "Z", 3500, 0.08, 0.24, True),
    ("PLMD", "Palomed Health", "Medical", "Z", 1800, 0.06, 0.63, True),
    ("SYLO", "Sylo Software", "Software", "Z''", 700, 0.18, 0.74, False),
    ("BRIX", "Brixton Building", "Industrial", "Z", 5200, 0.04, 0.22, True),
]
NAMES = {"HVP": ("Halvard Pay", "Payments", "Z''"), "BRTA": ("Brightline Apparel", "Apparel", "Z")}


def clean_company(rev0, g, gm, has_inv, noise=0.02):
    rows, rev = [], rev0
    re_ = rev0 * 0.6
    for i, y in enumerate(YEARS):
        if i:
            rev *= 1 + g + rng.normal(0, 0.02)
        e = lambda: 1 + rng.normal(0, noise)
        cogs = rev * (1 - gm) * e()
        sga = rev * min(0.18, gm - 0.10) * e()
        ppe = rev * 0.35 * e()
        dep = ppe * 0.11 * e()
        ebit = rev - cogs - sga - dep
        ni = ebit * 0.74
        cfo = ni * (1.15 + rng.normal(0, 0.06)) + dep * 0.8
        rec = rev * 50 / 365 * e()
        inv = (cogs * 60 / 365 * e()) if has_inv else 0.0
        pay = cogs * 45 / 365 * e()
        ca = rec + inv + rev * 0.15 * e()
        ta = ca + ppe + rev * 0.45 * e()
        cl = pay + rev * 0.08 * e()
        ltd = ta * 0.22 * e()
        tl = cl + ltd + ta * 0.05
        re_ += ni * 0.6
        rows.append(dict(year=y, revenue=rev, cogs=cogs, sga=sga, depreciation=dep, ebit=ebit, net_income=ni, cfo=cfo,
                         receivables=rec, inventory=inv, payables=pay, current_assets=ca, ppe=ppe, securities=0.0,
                         total_assets=ta, current_liabilities=cl, long_term_debt=ltd, total_liabilities=tl,
                         retained_earnings=re_, equity_book=ta - tl))
    return rows


def halvard_pay():
    """Revenue +30-38%/yr; receivables +55-70%/yr; CFO/NI slides from 1.05 to 0.38; 'partner prepayments' pile up."""
    rev = [480, 640, 860, 1150, 1560, 2080]
    dso = [62, 70, 84, 103, 126, 151]
    cash_conv = [1.05, 0.92, 0.78, 0.64, 0.50, 0.38]
    partner = [60, 140, 300, 560, 900, 1350]            # "prepayments to acquiring partners" (non-current)
    rows, re_ = [], 300
    for i, y in enumerate(YEARS):
        r = rev[i]
        cogs, sga = r * 0.45, r * (0.20 - 0.006 * i)
        ppe = 40 + 8 * i
        dep = 9 + 1.2 * i - (1.0 if i >= 4 else 0)       # depreciation quietly slows late on
        ebit = r * (0.22 + 0.012 * i)
        ni = ebit * 0.78
        cfo = ni * cash_conv[i]
        rec = r * dso[i] / 365
        cash = 350 + 260 * i
        ca = rec + cash + 30
        intang = 260 + 180 * i
        ta = ca + ppe + partner[i] + intang
        cl = r * 0.18
        ltd = 150 + 90 * i
        tl = cl + ltd + 60
        re_ += ni * 0.8
        rows.append(dict(year=y, revenue=r, cogs=cogs, sga=sga, depreciation=dep, ebit=ebit, net_income=ni, cfo=cfo,
                         receivables=rec, inventory=0.0, payables=r * 0.10, current_assets=ca, ppe=ppe, securities=0.0,
                         total_assets=ta, current_liabilities=cl, long_term_debt=ltd, total_liabilities=tl,
                         retained_earnings=re_, equity_book=ta - tl))
    return rows


def brightline_apparel():
    """Steady until 2016, then shipments pulled forward into distributors in 2017-2018."""
    rows = clean_company(1600, 0.06, 0.48, True, noise=0.005)
    push = {2017: (0.14, 74, 96, 0.035), 2018: (0.19, 92, 118, 0.06)}   # extra growth, DSO, DIO, margin give-up
    for i, row in enumerate(rows):
        if row["year"] in push:
            g, dso, dio, gm_drop = push[row["year"]]
            prev = rows[i - 1]
            k = (1 + g)
            for c in ("revenue", "cogs"):
                row[c] = prev[c] * k * (1.0 if c == "revenue" else 1 + gm_drop / 0.52)
            row["sga"] = prev["sga"] * 1.03
            row["ebit"] = row["revenue"] - row["cogs"] - row["sga"] - row["depreciation"]
            row["net_income"] = row["ebit"] * 0.74
            row["cfo"] = row["net_income"] * (0.55 if row["year"] == 2017 else 0.30)
            row["receivables"] = row["revenue"] * dso / 365
            row["inventory"] = row["cogs"] * dio / 365
            row["current_assets"] = row["receivables"] + row["inventory"] + row["revenue"] * 0.12
            row["total_assets"] = row["current_assets"] + row["ppe"] + row["revenue"] * 0.40
            row["total_liabilities"] = prev["total_liabilities"] * 1.12
            row["long_term_debt"] = prev["long_term_debt"] * 1.18
            row["retained_earnings"] = prev["retained_earnings"] + row["net_income"] * 0.6
            row["equity_book"] = row["total_assets"] - row["total_liabilities"]
    return rows


def main():
    frames, meta = [], []
    for t, (name, sector, model) in NAMES.items():
        rows = halvard_pay() if t == "HVP" else brightline_apparel()
        frames.append(pd.DataFrame(rows).assign(company=t))
        meta.append(dict(company=t, name=name, sector=sector, altman_model=model, planted=True))
    for t, name, sector, model, rev0, g, gm, inv in PEERS:
        frames.append(pd.DataFrame(clean_company(rev0, g, gm, inv)).assign(company=t))
        meta.append(dict(company=t, name=name, sector=sector, altman_model=model, planted=False))
    fin = pd.concat(frames, ignore_index=True)
    cols = ["company", "year"] + [c for c in fin.columns if c not in ("company", "year")]
    (HERE / "data").mkdir(exist_ok=True)
    fin[cols].round(2).to_csv(HERE / "data" / "demo_line_items.csv", index=False)
    pd.DataFrame(meta).to_csv(HERE / "data" / "demo_companies.csv", index=False)
    print(f"wrote {len(fin)} rows for {fin.company.nunique()} fictional companies")


if __name__ == "__main__":
    main()
