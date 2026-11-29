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
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices"],
    "sga": ["SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense"],
    "depreciation": ["Depreciation", "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                     "DepreciationAmortizationAndAccretionNet"],
    "ebit": ["OperatingIncomeLoss"],
    "net_income": ["IncomeLossFromContinuingOperations", "NetIncomeLoss", "ProfitLoss"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "receivables": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "inventory": ["InventoryNet"],
    "payables": ["AccountsPayableCurrent", "AccountsPayableTradeCurrent"],
    "current_assets": ["AssetsCurrent"],
    "ppe": ["PropertyPlantAndEquipmentNet"],
    "securities": ["LongTermInvestments", "MarketableSecuritiesNoncurrent", "AvailableForSaleSecuritiesNoncurrent"],
    "total_assets": ["Assets"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "total_liabilities": ["Liabilities"],
    "retained_earnings": ["RetainedEarningsAccumulatedDeficit"],
    "equity_book": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
}
FLOWS = {"revenue", "cogs", "sga", "depreciation", "ebit", "net_income", "cfo"}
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


def _facts_frame(facts: dict, item: str) -> pd.DataFrame:
    """All annual (10-K, full-year) values of one line item, one row per (period end, filing)."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    for tag in TAGS[item]:
        units = gaap.get(tag, {}).get("units", {})
        vals = units.get("USD")
        if not vals:
            continue
        df = pd.DataFrame(vals)
        df = df[df["form"].str.startswith("10-K")]
        df["end"] = pd.to_datetime(df["end"])
        if item in FLOWS:
            if "start" not in df:
                continue
            days = (df["end"] - pd.to_datetime(df["start"])).dt.days
            df = df[(days > 340) & (days < 380)]
        if len(df):
            df = df.assign(tag=tag, filed=pd.to_datetime(df["filed"]))
            return df[["end", "val", "filed", "accn", "tag"]]
    return pd.DataFrame(columns=["end", "val", "filed", "accn", "tag"])


def _fiscal_year(end: pd.Timestamp) -> int:
    return end.year if end.month >= 6 else end.year - 1   # a year ending Jan 2016 is fiscal 2015


def annual_line_items(cik: int, as_first_reported: bool = True) -> pd.DataFrame:
    """Index = fiscal year, columns = LINE_ITEMS. Missing items stay NaN."""
    facts = company_facts(cik)
    out = {}
    for item in TAGS:
        df = _facts_frame(facts, item)
        if df.empty:
            continue
        df = df.sort_values("filed", ascending=as_first_reported)
        first = df.drop_duplicates("end", keep="first")
        s = first.set_index("end")["val"].astype(float)
        s.index = [_fiscal_year(e) for e in s.index]
        out[item] = s[~s.index.duplicated(keep="last")]
    fin = pd.DataFrame(out).sort_index()
    fin.index.name = "year"
    return fin


def restatements(cik: int, min_change: float = 0.005) -> pd.DataFrame:
    """Values for the same period that a later 10-K changed by more than ``min_change`` (0.5%)."""
    facts = company_facts(cik)
    rows = []
    for item in TAGS:
        df = _facts_frame(facts, item)
        for end, g in df.groupby("end"):
            g = g.sort_values("filed")
            first, last = g.iloc[0], g.iloc[-1]
            if first["val"] and abs(last["val"] / first["val"] - 1) > min_change:
                rows.append({"item": item, "fiscal_year": _fiscal_year(end), "first_reported": first["val"],
                             "first_filed": first["filed"].date(), "latest": last["val"],
                             "latest_filed": last["filed"].date(), "change": last["val"] / first["val"] - 1})
    return pd.DataFrame(rows)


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
