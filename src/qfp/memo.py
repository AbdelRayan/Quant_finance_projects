"""Project 9: first-draft investment memo from SEC filings, a valuation done in code, and Claude.

Pipeline (each step is a plain function so it can be tested without the network):

    ticker -> company_data()   5-year financials from SEC XBRL (latest filed values) + market data
           -> valuation()      DCF bear/base/bull, peer multiples, WACC x growth sensitivity
           -> filing_text()    Items 1, 1A and 7 of the latest 10-K
           -> Claude (prompt.md as system prompt)        -> memo Markdown
           -> verify_memo()    every number traced to an input field, every citation checked

Units: money in USD millions, ratios as percent with one decimal, per-share values in USD.
Fiscal years are labelled by the calendar year in which they END (NVIDIA's year ending
January 2026 = FY2026, Microsoft's year ending June 2025 = FY2025), the way both companies name them.
"""
from __future__ import annotations

import math
import re
from statistics import median

import numpy as np
import pandas as pd

from . import sec_data as sd

# --------------------------------------------------------------------------- 1. SEC data
# item -> (XBRL tags, in order of preference; is it a flow over the year?)
MEMO_TAGS = {
    "revenue": (sd.TAGS["revenue"], True),
    "operating_income": (["OperatingIncomeLoss"], True),
    "net_income": (["NetIncomeLoss", "ProfitLoss"], True),
    "op_cash_flow": (["NetCashProvidedByUsedInOperatingActivities",
                      "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"], True),
    "capex": (["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"], True),
    "cash": (["CashAndCashEquivalentsAtCarryingValue",
              "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"], False),
    "cash_and_short_term_investments": (["CashCashEquivalentsAndShortTermInvestments"], False),
    "short_term_investments": (["ShortTermInvestments", "OtherShortTermInvestments"], False),
    "marketable_securities": (["MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"], False),
    "debt": (["LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"], False),
    "diluted_shares": (["WeightedAverageNumberOfDilutedSharesOutstanding"], True),
}
UNITLESS = {"diluted_shares"}   # XBRL unit "shares", not USD


def _series(facts: dict, item: str) -> pd.Series:
    """Latest-filed value per fiscal-year end (restated where a later 10-K changed it)."""
    tags, flow = MEMO_TAGS[item]
    if item in UNITLESS:
        rows = []
        gaap = facts.get("facts", {}).get("us-gaap", {})
        for prio, tag in enumerate(tags):
            for r in gaap.get(tag, {}).get("units", {}).get("shares", []):
                if r.get("form", "").startswith("10-K") and r.get("start"):
                    rows.append({**r, "tag": tag, "prio": prio})
        if not rows:
            return pd.Series(dtype=float)
        df = pd.DataFrame(rows)
        df["end"], df["filed"] = pd.to_datetime(df["end"]), pd.to_datetime(df["filed"])
        days = (df["end"] - pd.to_datetime(df["start"])).dt.days
        df = df[(days > 340) & (days < 380)]
    else:
        df = sd._facts_frame(facts, item, tags=tags, flow=flow)
        if item in sd.TAKE_LARGEST and len(df):
            df["prio"] = -df["val"].astype(float)
    if df.empty:
        return pd.Series(dtype=float)
    df = sd._pick(df, first=False)
    return df.set_index("end")["val"].astype(float).sort_index()


def financials(facts: dict, years: int = 5) -> pd.DataFrame:
    """One row per fiscal year (index = period end), raw USD, last ``years`` years with revenue."""
    cols = {k: _series(facts, k) for k in MEMO_TAGS}
    df = pd.DataFrame(cols).sort_index()
    df = df[df["revenue"].notna()]
    # keep only fiscal-year ends (drop odd dates from 52/53-week mismatches between tags)
    df = df[~df.index.duplicated(keep="last")]
    return df.iloc[-(years + 1):]   # one extra year for growth


def table(fin: pd.DataFrame) -> pd.DataFrame:
    """The 5-year table of the memo: USD millions and percentages, labelled FY<end year>."""
    t = pd.DataFrame(index=fin.index)
    m = 1e6
    t["revenue"] = fin["revenue"] / m
    t["revenue_growth_pct"] = fin["revenue"].pct_change() * 100
    t["operating_income"] = fin["operating_income"] / m
    t["operating_margin_pct"] = fin["operating_income"] / fin["revenue"] * 100
    t["net_income"] = fin["net_income"] / m
    t["net_margin_pct"] = fin["net_income"] / fin["revenue"] * 100
    t["op_cash_flow"] = fin["op_cash_flow"] / m
    t["capex"] = fin["capex"] / m
    t["free_cash_flow"] = (fin["op_cash_flow"] - fin["capex"]) / m
    t["fcf_margin_pct"] = t["free_cash_flow"] / t["revenue"] * 100
    t["cash_conversion_pct"] = t["free_cash_flow"] / t["net_income"] * 100
    t["cash"] = fin["cash"] / m
    # Liquid investments count as cash for net debt: the company's own total where it tags one,
    # else cash + short-term investments + current marketable securities.
    parts = fin["cash"] + fin["short_term_investments"].fillna(0) + fin["marketable_securities"].fillna(0)
    t["cash_and_liquid_investments"] = fin["cash_and_short_term_investments"].fillna(parts) / m
    t["debt"] = fin["debt"] / m
    t["net_debt"] = t["debt"].fillna(0) - t["cash_and_liquid_investments"]
    t.index = [f"FY{d.year}" for d in fin.index]
    t.attrs["period_ends"] = {f"FY{d.year}": f"{d:%Y-%m-%d}" for d in fin.index}
    return t.iloc[1:].round(1) if len(t) > 5 else t.round(1)


def data_gaps(fin: pd.DataFrame) -> list[str]:
    """Items tagged in an earlier year but missing in the latest one (XBRL gaps to check by hand)."""
    last, prev = fin.iloc[-1], fin.iloc[:-1]
    return [f"{c}: no XBRL value for FY{fin.index[-1].year} although earlier years have one"
            for c in fin.columns if pd.isna(last[c]) and prev[c].notna().any()]


def by_metric(t: pd.DataFrame) -> dict:
    """{metric: {FY: value}} so the memo can cite [COMPANY_DATA.revenue FY2025]."""
    out = {}
    for c in t.columns:
        out[c] = {fy: (None if pd.isna(v) else float(v)) for fy, v in t[c].items()}
    return out


# --------------------------------------------------------------------------- 2. valuation
def cagr(first: float, last: float, years: int) -> float | None:
    if first is None or last is None or first <= 0 or last <= 0 or years <= 0:
        return None
    return (last / first) ** (1 / years) - 1


def normalised_fcf(t: pd.DataFrame) -> float:
    """Median FCF margin over the table's years x latest revenue (USD m): one year with a large
    one-off payment (Coca-Cola's fairlife settlement) or a capex spike does not set the whole DCF."""
    return float(np.nanmedian(t["fcf_margin_pct"].to_numpy(float))) / 100 * float(t["revenue"].iloc[-1])


def dcf_per_share(fcf0, growth, terminal_g, wacc, net_debt, shares, years=5) -> float:
    """Five years of FCF growing at ``growth``, Gordon terminal value, minus net debt, per share."""
    if wacc <= terminal_g:
        raise ValueError("WACC must exceed terminal growth")
    pv, f = 0.0, fcf0
    for t in range(1, years + 1):
        f *= 1 + growth
        pv += f / (1 + wacc) ** t
    tv = f * (1 + terminal_g) / (wacc - terminal_g)
    pv += tv / (1 + wacc) ** years
    return (pv - net_debt) / shares


ERP = 0.05            # equity risk premium (assumption)
DEBT_SPREAD = 0.01    # pre-tax cost of debt = risk-free + 1 pt (investment-grade assumption)
TAX = 0.21            # US federal statutory rate
GROWTH_CLIP = (0.02, 0.20)


def adjusted_beta(raw: float) -> float:
    """Blume adjustment (2/3 raw + 1/3 market), the convention data vendors use for cost of capital:
    betas measured on past returns drift toward 1."""
    return 2 / 3 * raw + 1 / 3


def implied_growth(price: float, fcf0: float, net_debt: float, shares: float, wacc_: float,
                   terminal_g: float = 0.025) -> float | None:
    """Reverse DCF: the 5-year FCF growth the current price implies (bisection, -50%..+100%)."""
    f = lambda g: dcf_per_share(fcf0, g, terminal_g, wacc_, net_debt, shares) - price
    lo, hi = -0.5, 1.0
    if fcf0 <= 0 or f(lo) > 0 or f(hi) < 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def wacc(rf: float, beta: float, market_cap: float, debt: float) -> dict:
    ke = rf + beta * ERP
    kd = (rf + DEBT_SPREAD) * (1 - TAX)
    v = market_cap + max(debt, 0)
    w = ke * market_cap / v + kd * max(debt, 0) / v
    return {"cost_of_equity": ke, "after_tax_cost_of_debt": kd, "equity_weight": market_cap / v, "wacc": w}


def scenarios(base_growth: float, base_wacc: float) -> dict:
    """Bear / base / bull around the company's own history and its CAPM WACC (see README)."""
    return {
        "bear": {"growth": max(base_growth - 0.06, 0.0), "terminal_g": 0.020, "wacc": base_wacc + 0.010},
        "base": {"growth": base_growth, "terminal_g": 0.025, "wacc": base_wacc},
        "bull": {"growth": min(base_growth + 0.06, 0.30), "terminal_g": 0.030, "wacc": base_wacc - 0.005},
    }


def sensitivity(fcf0, net_debt, shares, base_growth, base_wacc, terminal_g=0.025) -> pd.DataFrame:
    """DCF value per share: rows = WACC (base -2..+2 pts), columns = growth (base -4..+4 pts)."""
    waccs = [base_wacc + d for d in (-0.02, -0.01, 0, 0.01, 0.02)]
    growths = [max(base_growth + d, 0.0) for d in (-0.04, -0.02, 0, 0.02, 0.04)]
    data = [[dcf_per_share(fcf0, g, terminal_g, w, net_debt, shares) if w > terminal_g else np.nan
             for g in growths] for w in waccs]
    return pd.DataFrame(data, index=[f"{w * 100:.1f}%" for w in waccs],
                        columns=[f"{g * 100:.1f}%" for g in growths])


def peer_multiples(peers: list[dict]) -> dict:
    """``peers``: [{ticker, fiscal_year_end, revenue, net_income, net_debt, market_cap}] (USD m)."""
    rows = []
    for p in peers:
        p = {k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in p.items()}
        ev = p["market_cap"] + p["net_debt"]
        rows.append({**p, "ev": round(ev, 1),
                     "ev_sales": round(ev / p["revenue"], 2) if p["revenue"] > 0 else None,
                     "pe": round(p["market_cap"] / p["net_income"], 1) if p["net_income"] > 0 else None})
    stats = {}
    for k in ("ev_sales", "pe"):
        v = sorted(r[k] for r in rows if r[k] is not None)
        if v:
            stats[k] = {"median": round(float(median(v)), 2), "low": float(v[0]), "high": float(v[-1]),
                        "p25": round(float(np.percentile(v, 25)), 2), "p75": round(float(np.percentile(v, 75)), 2),
                        "n": len(v)}
    return {"peers": rows, "stats": stats}


def implied_prices(stats: dict, revenue: float, net_income: float, net_debt: float, shares: float) -> dict:
    """Peer multiples applied to the company (USD m inputs, shares in millions) -> USD per share."""
    out = {}
    if "ev_sales" in stats:
        out["ev_sales"] = {k: round((stats["ev_sales"][k] * revenue - net_debt) / shares, 2)
                           for k in ("low", "p25", "median", "p75", "high")}
    if "pe" in stats and net_income > 0:
        out["pe"] = {k: round(stats["pe"][k] * net_income / shares, 2) for k in ("low", "p25", "median", "p75", "high")}
    return out


# --------------------------------------------------------------------------- 3. 10-K text
def filing_sections(text: str, max_words: int = 8000) -> dict:
    """Items 1, 1A and 7, each cut to its first ``max_words`` words (long filings run 30k+)."""
    out = {}
    for name, (a, b) in sd.TENK_ITEMS.items():
        sec = sd.extract_item(text, a, b)
        words = sec.split()
        out[name] = " ".join(words[:max_words]) + (" [...truncated]" if len(words) > max_words else "")
        out[f"{name}_words_total"] = len(words)
    return out


# --------------------------------------------------------------------------- 4. checks
CITE = re.compile(r"\[((?:COMPANY_DATA|VALUATION|FILING_TEXT)[^\]]*)\]")


def resolve(inputs: dict, cite: str):
    """'COMPANY_DATA.revenue FY2025' -> inputs['COMPANY_DATA']['revenue']['FY2025'] (None if absent)."""
    parts = [x for x in re.split(r"(?<!\d)\.|\.(?!\d)|[\s/]+", cite.strip()) if x]   # keep "12.4%" whole
    node = inputs
    for p in parts:
        if isinstance(node, list):   # list of rows: pick by ticker / name ("peer_table AMD.pe")
            hit = [r for r in node if isinstance(r, dict) and p.upper() in (str(r.get("ticker", "")).upper(),)]
            if hit:
                node = hit[0]
                continue
        if isinstance(node, dict) and p in node:
            node = node[p]
        elif isinstance(node, dict):
            low = {k.lower(): k for k in node}
            if p.lower() in low:
                node = node[low[p.lower()]]
            else:
                return None
        elif isinstance(node, list) and p.isdigit() and int(p) < len(node):
            node = node[int(p)]
        else:
            return None
    return node


def check_citations(memo: str, inputs: dict, rel_tol: float = 0.01) -> list[dict]:
    """For each [SOURCE.field ...] tag: does it resolve, and does a number just before it match?"""
    from .llm import _flatten, numbers_in
    out, last = [], 0
    for m in CITE.finditer(memo):
        seg = memo[max(last, memo.rfind("\n", 0, m.start()) + 1): m.start()]
        last = m.end()
        cite = m.group(1).split(";")[0].split(",")[0].strip()
        val = resolve(inputs, cite)
        nums = [x for x in numbers_in(seg) if not (1900 <= x <= 2100 and float(x).is_integer())]
        if val is None:
            status = "unresolved" if cite.split(".")[0] != "FILING_TEXT" else "text"
        elif cite.startswith("FILING_TEXT"):
            status = "text"
        elif not nums:
            status = "no_number"
        else:
            known = []
            for v in _flatten(val):
                known += [v, v * 100, v / 100, v / 1e3, v * 1e3, v * 1e6, v * 1e9 / 1e3]
            ok = any(abs(x - k) <= rel_tol * max(abs(k), 1e-9) or abs(x - k) < 0.051 for x in nums for k in known)
            status = "ok" if ok else "mismatch"
        out.append({"citation": m.group(1), "status": status, "numbers_before": nums[-3:]})
    return out


def find_in_10k(value_musd: float, text: str) -> str | None:
    """Is a USD-millions figure printed in the 10-K? Tries millions ('130,497') and thousands."""
    cands = [f"{round(value_musd):,}", f"{value_musd:,.1f}", f"{round(value_musd * 1000):,}"]
    t = text.replace(" ", " ")
    for c in cands:
        if re.search(rf"(?<![\d,.]){re.escape(c)}(?![\d,])", t):
            return c
    return None


SECTIONS = ["Company snapshot", "Thesis", "Financial trend", "Risks", "Catalysts", "Valuation view",
            "Draft view", "Open questions for diligence"]


def structure(memo: str) -> dict:
    heads = re.findall(r"(?m)^##\s+(.+?)\s*$", memo)
    view = re.search(r"(?is)##\s*Draft view.*?\b(Accumulate|Hold|Avoid)\b", memo)
    norm = [re.sub(r"[^a-z ]", "", h.lower()).strip() for h in heads]
    ok = len(norm) == len(SECTIONS) and all(n.startswith(s.lower()) for n, s in zip(norm, SECTIONS))
    return {"sections_ok": ok,
            "headings": heads, "words": len(re.sub(r"\[[^\]]*\]", "", memo).split()),
            "draft_view": view.group(1).title() if view else None,
            "not_provided": len(re.findall(r"(?i)not provided", memo))}


def safe(v):
    """JSON-safe float (NaN -> None)."""
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v
