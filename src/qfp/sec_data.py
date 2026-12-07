"""Load US company statements and MD&A text from SEC EDGAR (free, no key).

* ``annual_line_items(cik)``: the ``qfp.forensic.LINE_ITEMS`` per fiscal year from the XBRL
  "company facts" API. By default it takes the value **as first reported** (point in time: what
  an analyst knew then), and ``restatements(cik)`` lists every value a later filing changed.
* ``mdna_text(cik, fiscal_year)``: Item 7 (Management's Discussion and Analysis) of the 10-K.

The SEC asks every script to identify itself: set ``SEC_USER_AGENT="Your Name your@email"``.
data.sec.gov is blocked from the cloud container, so run this on your own computer.
"""
from __future__ import annotations

import html
import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

TAGS = {  # line item -> XBRL us-gaap tags, first match wins
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "SalesRevenueGoodsNet", "RevenueFromContractWithCustomerIncludingAssessedTax"],
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices",
             "CostOfServicesExcludingDepreciationDepletionAndAmortization",
             "CostOfGoodsAndServicesSoldExcludingDepreciationDepletionAndAmortization"],
    "sga": ["SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense"],
    "depreciation": ["Depreciation", "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                     "DepreciationAmortizationAndAccretionNet"],
    "ebit": ["OperatingIncomeLoss"],
    "net_income": ["IncomeLossFromContinuingOperations", "NetIncomeLoss", "ProfitLoss"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "receivables": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "inventory": ["InventoryNet", "InventoryFinishedGoodsNetOfReserves", "InventoryFinishedGoods"],
    "payables": ["AccountsPayableCurrent", "AccountsPayableTradeCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent"],
    "current_assets": ["AssetsCurrent"],
    "ppe": ["PropertyPlantAndEquipmentNet"],
    "securities": ["LongTermInvestments", "MarketableSecuritiesNoncurrent", "AvailableForSaleSecuritiesNoncurrent"],
    "total_assets": ["Assets"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt",
                       "ConvertibleLongTermNotesPayable", "ConvertibleDebtNoncurrent"],
    "total_liabilities": ["Liabilities"],
    "retained_earnings": ["RetainedEarningsAccumulatedDeficit"],
    "equity_book": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
}
# Items where a filing may tag both the total and a part (Under Armour tags net sales and total
# net revenues with different revenue tags, and swapped them between 10-Ks): take the largest.
TAKE_LARGEST = {"revenue"}
# Used only to fill gaps: EBIT ~ pre-tax income + interest expense (Nike, Honeywell, GE tag no
# operating income).
FALLBACK = {
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
}
FLOWS = {"pretax", "interest", "revenue", "cogs", "sga", "depreciation", "ebit", "net_income", "cfo"}
CACHE = Path(os.environ.get("QFP_SEC_CACHE", Path.home() / ".cache" / "qfp_sec"))


def _get(url: str) -> bytes:
    ua = os.environ.get("SEC_USER_AGENT")
    if not ua:
        raise RuntimeError('Set SEC_USER_AGENT="Your Name your@email" (the SEC requires it)')
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / re.sub(r"[^\w.-]", "_", url.split("//", 1)[1])
    if f.exists():
        return f.read_bytes()
    time.sleep(0.15)  # SEC limit: 10 requests / second
    data = urlopen(Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"}), timeout=60).read()
    f.write_bytes(data)
    return data


def company_facts(cik: int) -> dict:
    return json.loads(_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"))


def _facts_frame(facts: dict, item: str, tags: list[str] | None = None, flow: bool | None = None) -> pd.DataFrame:
    """All annual (10-K, full-year) values of one line item, one row per (period end, filing, tag).

    Every tag in ``TAGS[item]`` is read, not only the first one that has data: companies switch
    tags over time (e.g. ``SalesRevenueNet`` until 2017, ``RevenueFromContractWithCustomer...``
    after), so a first-match rule leaves whole years empty. ``prio`` = position in ``TAGS[item]``
    (for ``TAKE_LARGEST`` items: larger values first). ``tags`` / ``flow`` override the built-in
    tag list and the flow-vs-balance rule for items not in ``TAGS`` (Project 9 uses this).
    """
    gaap = facts.get("facts", {}).get("us-gaap", {})
    parts = []
    flow = (item in FLOWS) if flow is None else flow
    for prio, tag in enumerate(tags or {**TAGS, **FALLBACK}[item]):
        vals = gaap.get(tag, {}).get("units", {}).get("USD")
        if not vals:
            continue
        df = pd.DataFrame(vals)
        df = df[df["form"].str.startswith("10-K")].copy()
        df["end"] = pd.to_datetime(df["end"])
        if flow:
            if "start" not in df:
                continue
            days = (df["end"] - pd.to_datetime(df["start"])).dt.days
            df = df[(days > 340) & (days < 380)]
        if len(df):
            parts.append(df.assign(tag=tag, prio=prio, filed=pd.to_datetime(df["filed"]))
                         [["end", "val", "filed", "accn", "tag", "prio"]])
    if not parts:
        return pd.DataFrame(columns=["end", "val", "filed", "accn", "tag", "prio"])
    out = pd.concat(parts, ignore_index=True)
    if item in TAKE_LARGEST:
        out["prio"] = -out["val"].astype(float)
    return out


def _fiscal_year(end: pd.Timestamp) -> int:
    return end.year if end.month >= 6 else end.year - 1   # a year ending Jan 2016 is fiscal 2015


def _pick(df: pd.DataFrame, first: bool = True) -> pd.DataFrame:
    """One value per period end: the first (or latest) filing, and within it the preferred tag."""
    return df.sort_values(["filed", "prio"], ascending=[first, True]).drop_duplicates("end", keep="first")


def _series(facts: dict, item: str, first: bool) -> pd.Series:
    df = _facts_frame(facts, item)
    if df.empty:
        return pd.Series(dtype=float)
    s = _pick(df, first).sort_values("end").set_index("end")["val"].astype(float)
    s.index = [_fiscal_year(e) for e in s.index]
    return s[~s.index.duplicated(keep="last")]


def annual_line_items(cik: int | list[int], as_first_reported: bool = True) -> pd.DataFrame:
    """Index = fiscal year, columns = LINE_ITEMS. Missing items stay NaN.

    ``cik`` may be a list (a company that changed registrant, e.g. Medtronic Inc -> Medtronic plc
    in 2015): the first CIK wins, the others fill the years it does not cover.
    """
    if isinstance(cik, (list, tuple)):
        fin = annual_line_items(cik[0], as_first_reported)
        for c in cik[1:]:
            fin = fin.combine_first(annual_line_items(c, as_first_reported))
        return fin[[c for c in TAGS if c in fin]]
    facts = company_facts(cik)
    out = {item: s for item in TAGS if len(s := _series(facts, item, as_first_reported))}
    fin = pd.DataFrame(out).sort_index()
    pre, intr = _series(facts, "pretax", as_first_reported), _series(facts, "interest", as_first_reported)
    if len(pre):   # EBIT gaps: pre-tax income + interest expense (interest 0 if not tagged)
        est = pre.add(intr.reindex(pre.index).fillna(0.0))
        fin["ebit"] = fin["ebit"].combine_first(est) if "ebit" in fin else est
        fin = fin.reindex(sorted(fin.index))
    fin.index.name = "year"
    return fin[[c for c in TAGS if c in fin]]


def restatements(cik: int | list[int], min_change: float = 0.005) -> pd.DataFrame:
    """Values for the same period that a later 10-K changed by more than ``min_change`` (0.5%).

    First and latest values are compared on the same XBRL tag, so a company switching tags
    (with a slightly different definition) is not reported as a restatement.
    """
    if isinstance(cik, (list, tuple)):
        return pd.concat([restatements(c, min_change) for c in cik], ignore_index=True)
    facts = company_facts(cik)
    rows = []
    for item in TAGS:
        df = _facts_frame(facts, item)
        for end, g in df.groupby("end"):
            first = _pick(g, True).iloc[0]
            if item in TAKE_LARGEST:
                last = _pick(g, False).iloc[0]
            else:
                last = g[g["tag"] == first["tag"]].sort_values("filed").iloc[-1]
            if first["val"] and abs(last["val"] / first["val"] - 1) > min_change:
                rows.append({"item": item, "fiscal_year": _fiscal_year(end), "first_reported": first["val"],
                             "first_filed": first["filed"].date(), "latest": last["val"],
                             "latest_filed": last["filed"].date(), "change": last["val"] / first["val"] - 1})
    return pd.DataFrame(rows, columns=["item", "fiscal_year", "first_reported", "first_filed", "latest",
                                       "latest_filed", "change"])


# ------------------------------------------------------------------ MD&A text
def _filings(cik: int) -> pd.DataFrame:
    sub = json.loads(_get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))
    frames = [pd.DataFrame(sub["filings"]["recent"])]
    for extra in sub["filings"].get("files", []):
        frames.append(pd.DataFrame(json.loads(_get("https://data.sec.gov/submissions/" + extra["name"]))))
    f = pd.concat(frames, ignore_index=True)
    return f[f["form"].isin(["10-K", "10-K405", "10-KT"])]


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n\n", raw)
    text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", raw))
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n\s*\n(\s*\n)+", "\n\n", text).strip()


def extract_item7(text: str) -> str:
    """Item 7 ... up to Item 7A or Item 8. Picks the longest candidate (skips the table of contents)."""
    starts = [m.start() for m in re.finditer(r"(?i)item\s*7\s*[.:\-—]?\s*management'?s\s+discussion", text)]
    best = ""
    for s in starts:
        m = re.search(r"(?i)item\s*(7a|8)\s*[.:\-—]?\s*(quantitative|financial\s+statements)", text[s + 200:])
        seg = text[s: s + 200 + m.start()] if m else text[s: s + 400_000]
        if len(seg) > len(best):
            best = seg
    return best


def extract_item(text: str, start: str, end: str) -> str:
    """Longest stretch from a heading matching ``start`` to the next heading matching ``end``
    (the longest skips the table of contents, where headings sit a few lines apart)."""
    best = ""
    for m0 in re.finditer(start, text):
        s = m0.start()
        m = re.search(end, text[m0.end():])   # table-of-contents hits give tiny segments
        seg = text[s: m0.end() + m.start()] if m else ""
        if len(seg) > len(best):
            best = seg
    return best


TENK_ITEMS = {  # Item -> (start heading, next heading); both must start a line of the text.
    # Titles are not required: filings split them ("ITEM 1A. RIS K FACTORS", "Item 1A.\n\nRisk Factors"),
    # and cross-references ("see Item 1A. Risk Factors") sit mid-line, so line starts are what count.
    "business": (r"(?im)^[ \t]*item\s*1(?![0-9abc])", r"(?im)^[ \t]*item\s*1a(?![a-z0-9])"),
    "risk_factors": (r"(?im)^[ \t]*item\s*1a(?![a-z0-9])", r"(?im)^[ \t]*item\s*(?:1b|1c|2)(?![a-z0-9])"),
    "mdna": (r"(?im)^[ \t]*item\s*7(?![0-9a])", r"(?im)^[ \t]*item\s*(?:7a|8)(?![a-z0-9])"),
}


def latest_10k(cik: int, before: str | None = None) -> dict:
    """The latest 10-K (filed on or before ``before``, YYYY-MM-DD): url, filing date, period end, text."""
    f = _filings(cik)
    f = f[f["form"] == "10-K"]
    if before:
        f = f[f["filingDate"] <= before]
    row = f.sort_values("filingDate").iloc[-1]
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{row['accessionNumber'].replace('-', '')}/{row['primaryDocument']}"
    return {"url": url, "filed": row["filingDate"], "period_end": row["reportDate"],
            "text": html_to_text(_get(url).decode("utf-8", "ignore"))}


def tenk_for_period(cik: int, period_end: str) -> dict:
    """The 10-K whose report date is ``period_end`` (YYYY-MM-DD), same fields as ``latest_10k``."""
    f = _filings(cik)
    f = f[(f["form"] == "10-K") & (f["reportDate"] == period_end)].sort_values("filingDate")
    if f.empty:
        raise LookupError(f"no 10-K for period {period_end}")
    row = f.iloc[0]
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{row['accessionNumber'].replace('-', '')}/{row['primaryDocument']}"
    return {"url": url, "filed": row["filingDate"], "period_end": row["reportDate"],
            "text": html_to_text(_get(url).decode("utf-8", "ignore"))}


def mdna_text(cik: int, fiscal_year: int) -> dict:
    """{id, kind, date, text, url} for the 10-K covering ``fiscal_year``."""
    f = _filings(cik)
    f = f.assign(fy=pd.to_datetime(f["reportDate"]).map(_fiscal_year))
    row = f[f["fy"] == fiscal_year].sort_values("filingDate").iloc[0]
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{row['accessionNumber'].replace('-', '')}/{row['primaryDocument']}"
    text = extract_item7(html_to_text(_get(url).decode("utf-8", "ignore")))
    return {"id": f"10-K FY{fiscal_year} MD&A", "kind": "MD&A", "date": row["filingDate"], "text": text, "url": url}


def ticker_ciks() -> dict[str, int]:
    """Current ticker -> CIK map from the SEC (delisted tickers are missing: give their CIK in companies.json)."""
    data = json.loads(_get("https://www.sec.gov/files/company_tickers.json"))
    return {v["ticker"]: int(v["cik_str"]) for v in data.values()}
