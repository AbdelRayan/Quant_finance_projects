"""Build the clean master statements in data/clean/ (never edit these by hand).

* Halden Ltd: a fictional company with exactly consistent numbers (balance, subtotals, equity
  roll-forward and cash all tie), EUR thousands, UK-style labels.
* Apple, Coca-Cola, Walmart, Caterpillar: 3 fiscal years from SEC XBRL (latest filed values), each
  written in a different layout: own captions, units (millions vs thousands), newest-first or
  oldest-first columns, merged section headers, a notes column, dates or "FY24" headers.
* Real cases with known accounting problems, as first reported (data/cases/): Super Micro,
  Under Armour, Kraft Heinz.

    python make_test_files.py            # needs SEC_USER_AGENT for the real companies
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from qfp import sec_data as sd  # noqa: E402

CLEAN, CASES = HERE / "data" / "clean", HERE / "data" / "cases"

# item -> XBRL tags (first available per period wins), flow?
TAGS = {
    "cash": (["CashAndCashEquivalentsAtCarryingValue"], False),
    "receivables": (["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"], False),
    "inventories": (["InventoryNet"], False),
    "total_current_assets": (["AssetsCurrent"], False),
    "ppe": (["PropertyPlantAndEquipmentNet"], False),
    "goodwill": (["Goodwill"], False),
    "total_assets": (["Assets"], False),
    "payables": (["AccountsPayableCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent"], False),
    "borrowings": (["LongTermDebtAndCapitalLeaseObligations", "LongTermDebtNoncurrent", "LongTermDebt"], False),
    "total_current_liabilities": (["LiabilitiesCurrent"], False),
    "total_liabilities": (["Liabilities"], False),
    "total_equity": (["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity"], False),
    "total_liabilities_and_equity": (["LiabilitiesAndStockholdersEquity"], False),
    "revenue": (sd.TAGS["revenue"], True),
    "cogs": (["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"], True),
    "operating_income": (["OperatingIncomeLoss"], True),
    "net_income": (["ProfitLoss", "NetIncomeLoss"], True),
    "op_cash_flow": (["NetCashProvidedByUsedInOperatingActivities"], True),
    "dividends_paid": (["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"], True),
    "share_repurchases": (["PaymentsForRepurchaseOfCommonStock"], True),
    "cash_end_of_period": (["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"], False),
}


def xbrl_years(ticker: str, n: int = 3, first_reported: bool = False, last_fy_end: str | None = None) -> pd.DataFrame:
    """rows = items, cols = fiscal-year end year, USD."""
    facts = sd.company_facts(sd.ticker_ciks()[ticker] if ticker in sd.ticker_ciks() else ticker)
    cols = {}
    for item, (tags, flow) in TAGS.items():
        df = sd._facts_frame(facts, item, tags=tags, flow=flow)
        if df.empty:
            continue
        if item == "revenue":
            df["prio"] = -df["val"].astype(float)
        df = sd._pick(df, first=first_reported)
        cols[item] = df.set_index("end")["val"].astype(float)
    t = pd.DataFrame(cols).sort_index()
    t = t[t["revenue"].notna() & t["total_assets"].notna()]
    if last_fy_end:
        t = t[t.index <= pd.Timestamp(last_fy_end)]
    t = t.iloc[-n:]
    t.index = [d.year for d in t.index]
    return t.T


# --------------------------------------------------------------------------- writer
def write_book(path: Path, title: str, unit_note: str, factor: float, values: pd.DataFrame, sheets: dict,
               newest_first: bool = True, header=lambda y: str(y), label_col: int = 1, notes_col: bool = False):
    """``sheets``: {sheet name: [(caption, item or None for a merged section header)]}."""
    wb = Workbook()
    wb.remove(wb.active)
    years = sorted(values.columns, reverse=newest_first)
    for sname, lines in sheets.items():
        ws = wb.create_sheet(sname)
        ws.cell(1, 1, title).font = Font(bold=True, size=12)
        ws.cell(2, 1, unit_note).font = Font(italic=True)
        hdr = 4
        first = label_col + (1 if notes_col else 0) + 1
        if notes_col:
            ws.cell(hdr, label_col + 1, "Note")
        for j, y in enumerate(years):
            ws.cell(hdr, first + j, header(y)).font = Font(bold=True)
        r = hdr + 1
        for caption, item in lines:
            if item is None:      # section header merged across the row
                ws.cell(r, 1, caption).font = Font(bold=True)
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=first + len(years) - 1)
                ws.cell(r, 1).alignment = Alignment(horizontal="left")
            else:
                if item not in values.index:
                    continue
                ws.cell(r, label_col, caption)
                for j, y in enumerate(years):
                    v = values.loc[item, y]
                    if pd.notna(v):
                        ws.cell(r, first + j, round(v / factor, 1 if factor < 1e6 else 0))
                        ws.cell(r, first + j).number_format = '#,##0;(#,##0)'
            r += 1
        ws.column_dimensions["A"].width = 46 if label_col == 1 else 6
        if label_col == 2:
            ws.column_dimensions["B"].width = 46
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


# --------------------------------------------------------------------------- Halden (fictional, exact)
def halden() -> pd.DataFrame:
    years = [2022, 2023, 2024]
    rev = [84_000, 91_500, 98_200]
    v = {y: {} for y in years}
    eq0, cash0 = 41_000.0, 9_300.0
    for i, y in enumerate(years):
        d = v[y]
        d["revenue"] = rev[i]
        d["cogs"] = round(rev[i] * 0.58)
        d["operating_income"] = round(rev[i] * 0.12)
        d["net_income"] = round(d["operating_income"] * 0.74)
        d["dividends_paid"] = round(d["net_income"] * 0.40)
        d["share_repurchases"] = 0
        d["op_cash_flow"] = round(d["net_income"] * 1.25)
        d["receivables"] = round(rev[i] * 0.16)
        d["inventories"] = round(d["cogs"] * 0.19)
        cash = cash0 + 1_150 * (i + 1)
        d["cash"] = d["cash_end_of_period"] = cash
        d["total_current_assets"] = d["cash"] + d["receivables"] + d["inventories"] + 2_100
        d["ppe"] = 38_000 + 1_800 * i
        d["intangibles"] = 12_400 - 300 * i
        d["total_non_current_assets"] = d["ppe"] + d["intangibles"] + 3_200
        d["total_assets"] = d["total_current_assets"] + d["total_non_current_assets"]
        eq = (eq0 if i == 0 else v[years[i - 1]]["total_equity"]) + d["net_income"] - d["dividends_paid"]
        d["total_equity"] = eq
        d["payables"] = round(d["cogs"] * 0.13)
        d["total_current_liabilities"] = d["payables"] + 6_900
        d["total_liabilities"] = d["total_assets"] - eq
        d["borrowings"] = d["total_liabilities"] - d["total_current_liabilities"] - 2_500
        d["total_liabilities_and_equity"] = d["total_liabilities"] + eq
    return pd.DataFrame(v).astype(float)


SHEETS_HALDEN = {
    "Balance sheet": [("ASSETS", None), ("Current assets", None), ("Cash at bank and in hand", "cash"),
                      ("Debtors", "receivables"), ("Stock", "inventories"), ("Total current assets", "total_current_assets"),
                      ("Non-current assets", None), ("Tangible fixed assets", "ppe"), ("Intangible assets", "intangibles"),
                      ("Total non-current assets", "total_non_current_assets"), ("Total assets", "total_assets"),
                      ("EQUITY AND LIABILITIES", None), ("Trade creditors", "payables"),
                      ("Total current liabilities", "total_current_liabilities"), ("Bank loans due after one year", "borrowings"),
                      ("Total liabilities", "total_liabilities"), ("Total equity", "total_equity"),
                      ("Total equity and liabilities", "total_liabilities_and_equity")],
    "Income statement": [("Turnover", "revenue"), ("Cost of sales", "cogs"), ("Operating profit", "operating_income"),
                         ("Profit for the year", "net_income")],
    "Cash flow": [("Cash generated from operations", "op_cash_flow"), ("Dividends paid", "dividends_paid"),
                  ("Cash at bank at end of year", "cash_end_of_period")],
}

# Real companies: each with its own captions (close to its 10-K) and layout
REAL = {
    "AAPL": {"title": "Apple Inc. - Consolidated Financial Statements", "unit": "(In millions)", "factor": 1e6,
             "newest_first": True, "header": lambda y: f"September {y}", "label_col": 1, "notes_col": False,
             "sheets": {"Balance Sheets": [("ASSETS:", None), ("Cash and cash equivalents", "cash"), ("Accounts receivable, net", "receivables"),
                                           ("Inventories", "inventories"), ("Total current assets", "total_current_assets"),
                                           ("Property, plant and equipment, net", "ppe"), ("Total assets", "total_assets"),
                                           ("LIABILITIES AND SHAREHOLDERS' EQUITY:", None), ("Accounts payable", "payables"),
                                           ("Total current liabilities", "total_current_liabilities"), ("Term debt", "borrowings"),
                                           ("Total liabilities", "total_liabilities"), ("Total shareholders' equity", "total_equity"),
                                           ("Total liabilities and shareholders' equity", "total_liabilities_and_equity")],
                        "Operations": [("Total net sales", "revenue"), ("Total cost of sales", "cogs"),
                                       ("Operating income", "operating_income"), ("Net income", "net_income")],
                        "Cash Flows": [("Cash generated by operating activities", "op_cash_flow"),
                                       ("Payments for dividends and dividend equivalents", "dividends_paid"),
                                       ("Repurchases of common stock", "share_repurchases"),
                                       ("Cash, cash equivalents, and restricted cash and cash equivalents, ending balances", "cash_end_of_period")]}},
    "KO": {"title": "THE COCA-COLA COMPANY AND SUBSIDIARIES", "unit": "(In thousands of U.S. dollars)", "factor": 1e3,
           "newest_first": True, "header": lambda y: f"December 31, {y}", "label_col": 1, "notes_col": True,
           "sheets": {"Balance Sheet": [("ASSETS", None), ("Cash and cash equivalents", "cash"),
                                        ("Trade accounts receivable, less allowances", "receivables"), ("Inventories", "inventories"),
                                        ("TOTAL CURRENT ASSETS", "total_current_assets"), ("Property, plant and equipment — net", "ppe"),
                                        ("Goodwill", "goodwill"), ("TOTAL ASSETS", "total_assets"), ("LIABILITIES AND EQUITY", None),
                                        ("Accounts payable and accrued expenses", "payables"),
                                        ("TOTAL CURRENT LIABILITIES", "total_current_liabilities"), ("Long-term debt", "borrowings"),
                                        ("TOTAL EQUITY", "total_equity"), ("TOTAL LIABILITIES AND EQUITY", "total_liabilities_and_equity")],
                      "Income Statement": [("Net Operating Revenues", "revenue"), ("Cost of goods sold", "cogs"),
                                           ("OPERATING INCOME", "operating_income"), ("CONSOLIDATED NET INCOME", "net_income")],
                      "Cash Flows": [("Net Cash Provided by Operating Activities", "op_cash_flow"), ("Dividends", "dividends_paid"),
                                     ("Purchases of stock for treasury", "share_repurchases"),
                                     ("Cash and cash equivalents and restricted cash at end of year", "cash_end_of_period")]}},
    "WMT": {"title": "Walmart Inc. Consolidated Statements", "unit": "Amounts in millions", "factor": 1e6,
            "newest_first": True, "header": lambda y: f"Fiscal Years Ended January 31, {y}", "label_col": 1, "notes_col": False,
            "sheets": {"Balance Sheets": [("Current assets:", None), ("Cash and cash equivalents", "cash"), ("Receivables, net", "receivables"),
                                          ("Inventories", "inventories"), ("Total current assets", "total_current_assets"),
                                          ("Property and equipment, net", "ppe"), ("Goodwill", "goodwill"), ("Total assets", "total_assets"),
                                          ("Current liabilities:", None), ("Accounts payable", "payables"),
                                          ("Total current liabilities", "total_current_liabilities"), ("Long-term debt", "borrowings"),
                                          ("Total equity", "total_equity"), ("Total liabilities, redeemable noncontrolling interest, and equity", "total_liabilities_and_equity")],
                       "Income": [("Total revenues", "revenue"), ("Cost of sales", "cogs"), ("Operating income", "operating_income"),
                                  ("Consolidated net income", "net_income")],
                       "Cash Flows": [("Net cash provided by operating activities", "op_cash_flow"), ("Dividends paid", "dividends_paid"),
                                      ("Purchase of Company stock", "share_repurchases"),
                                      ("Cash, cash equivalents and restricted cash at end of year", "cash_end_of_period")]}},
    "CAT": {"title": "Caterpillar Inc. Consolidated Results", "unit": "Dollars in millions", "factor": 1e6,
            "newest_first": False, "header": lambda y: f"FY{str(y)[2:]}", "label_col": 2, "notes_col": False,
            "sheets": {"Financial Position": [("Assets", None), ("Cash and cash equivalents", "cash"), ("Receivables - trade and other", "receivables"),
                                              ("Inventories", "inventories"), ("Total current assets", "total_current_assets"),
                                              ("Property, plant and equipment - net", "ppe"), ("Goodwill", "goodwill"), ("Total assets", "total_assets"),
                                              ("Liabilities", None), ("Accounts payable", "payables"),
                                              ("Total current liabilities", "total_current_liabilities"),
                                              ("Long-term debt due after one year", "borrowings"), ("Total liabilities", "total_liabilities"),
                                              ("Total shareholders' equity", "total_equity"),
                                              ("Total liabilities and shareholders' equity", "total_liabilities_and_equity")],
                       "Results of Operations": [("Total sales and revenues", "revenue"), ("Cost of goods sold", "cogs"),
                                                 ("Operating profit", "operating_income"), ("Profit", "net_income")],
                       "Cash Flow": [("Net cash provided by (used for) operating activities", "op_cash_flow"),
                                     ("Dividends paid", "dividends_paid"), ("Common shares repurchased", "share_repurchases"),
                                     ("Cash, cash equivalents and restricted cash at end of period", "cash_end_of_period")]}},
}
GENERIC = {name: [(lab, item) for lab, item in lines] for name, lines in REAL["AAPL"]["sheets"].items()}
CASE_LIST = {"SMCI": ("Super Micro Computer", "2017-06-30"), "UAA": ("Under Armour", "2016-12-31"),
             "KHC": ("Kraft Heinz", "2018-12-29")}


def main():
    h = halden()
    write_book(CLEAN / "halden_FY24.xlsx", "Halden Ltd (fictional) - Financial statements", "All figures in EUR thousands",
               1e3, h * 1e3, SHEETS_HALDEN, newest_first=False, header=lambda y: f"FY{y}")
    print("halden", h.shape)
    for t, spec in REAL.items():
        v = xbrl_years(t)
        write_book(CLEAN / f"{t.lower()}_FY{str(max(v.columns))[2:]}.xlsx", spec["title"], spec["unit"], spec["factor"], v,
                   spec["sheets"], spec["newest_first"], spec["header"], spec["label_col"], spec["notes_col"])
        print(t, list(v.columns))
    for t, (name, end) in CASE_LIST.items():
        v = xbrl_years(t, first_reported=True, last_fy_end=end)
        sheets = {k: [(lab.replace("Term debt", "Long-term debt"), it) for lab, it in lines] for k, lines in GENERIC.items()}
        sheets["Balance Sheets"].insert(6, ("Goodwill", "goodwill"))
        write_book(CASES / f"{t.lower()}_FY{str(max(v.columns))[2:]}.xlsx", f"{name} - as first reported (SEC XBRL)",
                   "(In millions)", 1e6, v, sheets, True, lambda y: f"FY{y}")
        print(t, list(v.columns))


if __name__ == "__main__":
    main()
