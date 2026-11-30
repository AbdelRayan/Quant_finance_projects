"""Forensic accounting maths: the numbers half of the fraud detector. No LLM in this file.

Input: one row per company per fiscal year of plain statement line items (``LINE_ITEMS``).
Output: a ratio panel with the Beneish M-Score and its 8 parts, Altman Z-Score, accruals,
working-capital days (DSO, DIO, DPO), margins, cash conversion, and rule-based red flags.

Plain-words cheat sheet
-----------------------
DSO  days sales outstanding  = receivables / revenue x 365   how many days customers take to pay
DIO  days inventory          = inventory / COGS x 365        how long goods sit before being sold
DPO  days payables           = payables / COGS x 365         how long the company takes to pay suppliers
Accruals ratio               = (net income - operating cash flow) / average total assets
                               profit that has not (yet) turned into cash, as a share of the company
Cash conversion              = operating cash flow / net income   1.0 = every euro of profit arrived as cash
Beneish M-Score              8 ratios that each go up when earnings are being pushed; > -1.78 = "likely manipulator"
Altman Z-Score               5 ratios for bankruptcy risk; < 1.81 distress, > 2.99 safe (Z'' for non-manufacturers)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Statement line items the panel needs (same currency and unit within a company).
LINE_ITEMS = {
    "revenue": "Revenue (sales)",
    "cogs": "Cost of goods sold / cost of revenue",
    "sga": "Selling, general and administrative expense",
    "depreciation": "Depreciation and amortisation of PP&E",
    "ebit": "Operating profit (earnings before interest and tax)",
    "net_income": "Net income from continuing operations",
    "cfo": "Cash flow from operating activities",
    "receivables": "Trade receivables, net",
    "inventory": "Inventory",
    "payables": "Trade payables",
    "current_assets": "Total current assets",
    "ppe": "Property, plant and equipment, net",
    "securities": "Long-term investments / securities",
    "total_assets": "Total assets",
    "current_liabilities": "Total current liabilities",
    "long_term_debt": "Long-term debt",
    "total_liabilities": "Total liabilities",
    "retained_earnings": "Retained earnings",
    "equity_book": "Shareholders' equity (book)",
    "market_cap": "Market value of equity at year end (optional)",
}

# Beneish (1999) 8-variable model.
BENEISH_COEF = {"const": -4.84, "DSRI": 0.920, "GMI": 0.528, "AQI": 0.404, "SGI": 0.892,
                "DEPI": 0.115, "SGAI": -0.172, "TATA": 4.679, "LVGI": -0.327}
BENEISH_THRESHOLD = -1.78
BENEISH_PLAIN = {
    "DSRI": "Receivables growing faster than sales (customers not paying, or fake sales)",
    "GMI": "Gross margin shrinking (pressure to make up profits elsewhere)",
    "AQI": "More assets that are neither cash-like nor plant (costs parked on the balance sheet)",
    "SGI": "Sales growth (fast growers are under pressure to keep it up)",
    "DEPI": "Depreciation slowing (assets written off more slowly to lift profit)",
    "SGAI": "Overheads rising faster than sales",
    "LVGI": "Debt rising relative to assets",
    "TATA": "Profit not backed by cash (total accruals / total assets)",
}
ALTMAN_ZONES = {"Z": (1.81, 2.99), "Z'": (1.23, 2.90), "Z''": (1.10, 2.60)}  # (distress below, safe above)

PATTERNS = ("channel_stuffing", "premature_revenue_recognition", "capitalized_expenses",
            "related_party_transactions", "inventory_obsolescence_hiding",
            "receivables_quality_deterioration", "off_balance_sheet_concealment",
            "cookie_jar_reserves", "round_tripping", "none_yet")


def _div(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = a / b
    return np.where(np.isfinite(out), out, np.nan)


def ratios(fin: pd.DataFrame, model: str = "Z") -> pd.DataFrame:
    """Ratio panel for ONE company. ``fin``: index = fiscal year (sorted), columns = LINE_ITEMS.

    ``model``: "Z" (manufacturers; falls back to Z' when market_cap is missing) or "Z''" (services).

    Missing optional items (inventory, securities, market_cap ...) are treated as 0 or fall back
    as documented; a ratio that needs a missing item is NaN, never silently 0.
    """
    f = fin.sort_index().astype(float).copy()
    for c in LINE_ITEMS:
        if c not in f:
            f[c] = np.nan
    for c in ("inventory", "securities", "long_term_debt"):   # not tagged / not printed -> none
        f[c] = f[c].fillna(0.0)
    # total liabilities not tagged (Honeywell, HP, Nike): total assets - equity, year by year
    f["total_liabilities"] = f["total_liabilities"].fillna(f["total_assets"] - f["equity_book"])
    p = f.shift(1)  # prior year
    r = pd.DataFrame(index=f.index)

    # --- plain ratios
    r["revenue"] = f["revenue"]
    r["revenue_growth"] = _div(f["revenue"], p["revenue"]) - 1
    r["gross_margin"] = _div(f["revenue"] - f["cogs"], f["revenue"])
    r["sga_pct_revenue"] = _div(f["sga"], f["revenue"])
    r["ebit_margin"] = _div(f["ebit"], f["revenue"])
    r["dso"] = _div(f["receivables"], f["revenue"]) * 365
    r["dio"] = _div(f["inventory"], f["cogs"]) * 365
    r["dpo"] = _div(f["payables"], f["cogs"]) * 365
    r["cash_conversion_cycle"] = r["dso"] + r["dio"] - r["dpo"]
    avg_ta = (f["total_assets"] + p["total_assets"].fillna(f["total_assets"])) / 2
    r["accruals_ratio"] = _div(f["net_income"] - f["cfo"], avg_ta)
    r["cash_conversion"] = _div(f["cfo"], f["net_income"])
    r["receivables_growth"] = _div(f["receivables"], p["receivables"]) - 1

    # --- Beneish M-Score parts (each ~1.0 for a steady company)
    soft = lambda x: 1 - _div(x["current_assets"] + x["ppe"] + x["securities"], x["total_assets"])
    dep_rate = lambda x: _div(x["depreciation"], x["depreciation"] + x["ppe"])
    lev = lambda x: _div(x["current_liabilities"] + x["long_term_debt"], x["total_assets"])
    gm = lambda x: _div(x["revenue"] - x["cogs"], x["revenue"])
    r["DSRI"] = _div(_div(f["receivables"], f["revenue"]), _div(p["receivables"], p["revenue"]))
    r["GMI"] = _div(gm(p), gm(f))
    if f["cogs"].isna().all():   # no cost of sales at all (Visa, Mastercard, PayPal): GMI neutral (1.0)
        r["GMI"] = np.where(f["revenue"].notna() & p["revenue"].notna(), 1.0, np.nan)
    r["AQI"] = _div(soft(f), soft(p))
    r["SGI"] = _div(f["revenue"], p["revenue"])
    r["DEPI"] = _div(dep_rate(p), dep_rate(f))
    r["SGAI"] = _div(_div(f["sga"], f["revenue"]), _div(p["sga"], p["revenue"]))
    r["LVGI"] = _div(lev(f), lev(p))
    r["TATA"] = _div(f["net_income"] - f["cfo"], f["total_assets"])
    m = BENEISH_COEF["const"]
    for k, c in BENEISH_COEF.items():
        if k != "const":
            m = m + c * r[k]
    r["m_score"] = m
    r["m_flag"] = r["m_score"] > BENEISH_THRESHOLD

    # --- Altman Z (original, manufacturers) or Z'' (non-manufacturers / service firms)
    x1 = _div(f["current_assets"] - f["current_liabilities"], f["total_assets"])
    x2 = _div(f["retained_earnings"], f["total_assets"])
    x3 = _div(f["ebit"], f["total_assets"])
    x5 = _div(f["revenue"], f["total_assets"])
    if model == "Z" and f["market_cap"].notna().all():
        x4 = _div(f["market_cap"], f["total_liabilities"])
        r["altman_z"] = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5
    elif model in ("Z", "Z'"):   # no market value: Altman's Z' uses book equity
        model = "Z'"
        x4 = _div(f["equity_book"], f["total_liabilities"])
        r["altman_z"] = 0.717 * x1 + 0.847 * x2 + 3.107 * x3 + 0.420 * x4 + 0.998 * x5
    else:                        # Z'': non-manufacturers and service firms (no sales/assets term)
        model = "Z''"
        x4 = _div(f["equity_book"], f["total_liabilities"])
        r["altman_z"] = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    lo, hi = ALTMAN_ZONES[model]
    r["altman_model"] = model
    r["altman_zone"] = np.where(r["altman_z"] < lo, "distress", np.where(r["altman_z"] > hi, "safe", "grey"))
    r.loc[r["altman_z"].isna(), "altman_zone"] = None
    return r


def beneish_contributions(r: pd.DataFrame) -> pd.DataFrame:
    """How much each part adds to the M-Score relative to a 'steady' company (all ratios 1, TATA 0)."""
    out = pd.DataFrame(index=r.index)
    for k, c in BENEISH_COEF.items():
        if k == "const":
            continue
        base = 0.0 if k == "TATA" else 1.0
        out[k] = c * (r[k] - base)
    return out


def panel(fin_long: pd.DataFrame, models: dict | None = None) -> pd.DataFrame:
    """Ratios for many companies. ``fin_long`` has columns company, year + LINE_ITEMS."""
    models = models or {}
    parts = []
    for co, g in fin_long.groupby("company", sort=False):
        r = ratios(g.set_index("year").drop(columns=["company"], errors="ignore"), models.get(co, "Z"))
        r.insert(0, "company", co)
        parts.append(r.reset_index().rename(columns={"index": "year"}))
    return pd.concat(parts, ignore_index=True)


# ------------------------------------------------------------------ rule-based red flags
RULES = [  # (id, plain description, test on one year row + prior row)
    ("m_score_above_threshold", "Beneish M-Score above -1.78", lambda r, p: r["m_score"] > BENEISH_THRESHOLD),
    ("dso_jump", "DSO up more than 20% in a year", lambda r, p: r["dso"] > 1.2 * p["dso"]),
    ("receivables_outgrow_sales", "Receivables grew 10+ points faster than revenue",
     lambda r, p: r["receivables_growth"] - r["revenue_growth"] > 0.10),
    # accruals > 0 = profit above cash flow; without it a loss year with positive cash flow
    # (negative ratio) would fire although cash beat profit
    ("weak_cash_conversion", "Operating cash flow below 80% of net income",
     lambda r, p: r["cash_conversion"] < 0.8 and r["accruals_ratio"] > 0),
    ("high_accruals", "Accruals above 5% of assets", lambda r, p: r["accruals_ratio"] > 0.05),
    ("dio_jump", "Inventory days up more than 20%", lambda r, p: r["dio"] > 1.2 * p["dio"]),
    ("margin_squeeze", "Gross margin down more than 3 points", lambda r, p: r["gross_margin"] < p["gross_margin"] - 0.03),
    ("altman_distress", "Altman Z in the distress zone", lambda r, p: r["altman_zone"] == "distress"),
]


def red_flags(r: pd.DataFrame) -> pd.DataFrame:
    """One row per (year, rule) that fires. ``r`` = ratios() output for one company."""
    rows = []
    for i in range(len(r)):
        row, prev = r.iloc[i], (r.iloc[i - 1] if i else pd.Series(np.nan, index=r.columns))
        for rid, text, test in RULES:
            try:
                hit = bool(test(row, prev))
            except (TypeError, ValueError):
                hit = False
            if hit:
                rows.append({"year": r.index[i], "rule": rid, "description": text})
    return pd.DataFrame(rows, columns=["year", "rule", "description"])


def quant_risk_score(r: pd.DataFrame) -> float:
    """A 1-10 numbers-only score for the latest year: 1 + 2.25 per rule that fires (4+ rules = 10).

    Baseline to compare with the LLM's composite_risk_score (the LLM adds the narrative).
    """
    f = red_flags(r)
    fired = f.loc[f["year"] == r.index[-1], "rule"].nunique()
    return round(min(10.0, 1 + 2.25 * fired), 1)


def to_llm_panel(r: pd.DataFrame, restatements: list[dict] | None = None, decimals: int = 3) -> dict:
    """The quantitative half of the prompt's input, as compact JSON-ready dict."""
    keep = ["revenue", "revenue_growth", "gross_margin", "sga_pct_revenue", "dso", "dio", "dpo",
            "cash_conversion_cycle", "accruals_ratio", "cash_conversion", "receivables_growth",
            "DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI", "TATA", "m_score", "altman_z", "altman_zone"]
    keep = [k for k in keep if k in r]
    years = {}
    for y, row in r[keep].iterrows():
        years[str(y)] = {k: (None if pd.isna(v) else (round(float(v), decimals) if not isinstance(v, str) else v))
                         for k, v in row.items()}
    return {"years": years, "beneish_threshold": BENEISH_THRESHOLD,
            "altman_model": r["altman_model"].iloc[0] if "altman_model" in r else "Z",
            "rule_flags": red_flags(r).astype({"year": str}).to_dict("records"),
            "restatement_history": restatements or []}
