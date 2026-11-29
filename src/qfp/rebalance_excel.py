"""Excel multi-asset tracker: holdings, prices, returns and risk as live Excel formulas,
plus the latest rebalancing proposal.

Open it in Excel 365: column F of Holdings pulls the latest close with STOCKHISTORY (needs
an internet connection and Microsoft 365); every other number recalculates from the Prices
sheet, so pasting new prices updates weights, returns and volatility.
"""
from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import rebalance as rb

HEAD = PatternFill("solid", fgColor="1F4FA8")
HFONT = Font(bold=True, color="FFFFFF")
NOTE = Font(italic=True, color="666666")


def _header(ws, row, cols):
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=row, column=j, value=c)
        cell.fill, cell.font = HEAD, HFONT
        cell.alignment = Alignment(horizontal="center", wrap_text=True)


def write_workbook(book: rb.Book, rm: rb.RiskModel, proposal: dict, path) -> None:
    wb = Workbook()
    T = book.tickers
    cols = T + [book.market_index]
    n = len(book.prices)

    # --- Prices
    wp = wb.active
    wp.title = "Prices"
    _header(wp, 1, ["Date"] + cols)
    for i, (d, row) in enumerate(book.prices[cols].iterrows(), 2):
        wp.cell(row=i, column=1, value=d.date())
        for j, t in enumerate(cols, 2):
            wp.cell(row=i, column=j, value=float(row[t]))
    last_row = n + 1

    # --- Returns (formulas)
    wr = wb.create_sheet("Returns")
    _header(wr, 1, ["Date"] + cols)
    for i in range(3, last_row + 1):
        wr.cell(row=i, column=1, value=f"=Prices!A{i}")
        for j in range(2, len(cols) + 2):
            L = get_column_letter(j)
            wr.cell(row=i, column=j, value=f"=Prices!{L}{i}/Prices!{L}{i - 1}-1")

    # --- Holdings
    wh = wb.create_sheet("Holdings", 0)
    wh["A1"] = f"Multi-asset tracker  |  as of {book.as_of.date()}  |  {book.meta.get('data_source', '')}"
    wh["A1"].font = Font(bold=True, size=12)
    _header(wh, 3, ["Ticker", "Name", "Sector", "Shares", "Price (Prices sheet)", "Live price (Excel 365)",
                    "Market value", "Weight", "Benchmark weight", "Drift (pts)"])
    sh = rb.shares_held(book)
    r0 = 4
    for k, t in enumerate(T):
        r = r0 + k
        col = get_column_letter(cols.index(t) + 2)
        wh.append([t, book.securities.loc[t, "name"], book.securities.loc[t, "sector"], int(sh[t]),
                   f"=Prices!{col}{last_row}",
                   f'=IFERROR(_xlfn.TAKE(_xlfn.STOCKHISTORY("{t}",TODAY()-10,TODAY(),0,0,1),-1),"n/a")',
                   f"=D{r}*E{r}", None, float(book.benchmark[t]), f"=(H{r}-I{r})*100"])
    rc = r0 + len(T)
    wh.append(["CASH", "Cash", "Cash", None, None, None, book.cash, None, float(book.benchmark["CASH"]),
               f"=(H{rc}-I{rc})*100"])
    rt = rc + 1
    wh.append(["TOTAL", None, None, None, None, None, f"=SUM(G{r0}:G{rc})", f"=SUM(H{r0}:H{rc})",
               f"=SUM(I{r0}:I{rc})"])
    for r in range(r0, rc + 1):
        wh[f"H{r}"] = f"=G{r}/$G${rt}"
        for c, fmt in [("E", "#,##0.00"), ("G", "$#,##0"), ("H", "0.0%"), ("I", "0.0%"), ("J", "+0.0;-0.0")]:
            wh[f"{c}{r}"].number_format = fmt
    wh[f"G{rt}"].number_format = "$#,##0"
    wh[f"A{rt + 2}"] = ("Live price needs Microsoft 365 (STOCKHISTORY). Value and weight use the Prices sheet; "
                       "paste fresh prices there (or run run.py --live) to update everything.")
    wh[f"A{rt + 2}"].font = NOTE

    # --- Risk (formulas over the last 252 returns)
    wk = wb.create_sheet("Risk", 1)
    _header(wk, 1, ["Ticker", "Annual return (1y avg)", "Annual volatility (1y)", f"Beta vs {book.market_index} (1y)",
                    "Weight", "Return x weight"])
    a, b = last_row - 251, last_row
    mcol = get_column_letter(cols.index(book.market_index) + 2)
    for k, t in enumerate(T, 2):
        col = get_column_letter(cols.index(t) + 2)
        rng, mrng = f"Returns!{col}{a}:{col}{b}", f"Returns!{mcol}{a}:{mcol}{b}"
        wk.append([t, f"=AVERAGE({rng})*252", f"=STDEV({rng})*SQRT(252)", f"=SLOPE({rng},{mrng})",
                   f"=Holdings!H{r0 + k - 2}", f"=B{k}*E{k}"])
        for c, fmt in [("B", "0.0%"), ("C", "0.0%"), ("D", "0.00"), ("E", "0.0%"), ("F", "0.00%")]:
            wk[f"{c}{k}"].number_format = fmt
    e = len(T) + 1
    wk.append(["Portfolio", f"=SUM(F2:F{e})", rb.metrics(book, rm, rb.weights(book))["volatility"],
               f"=SUMPRODUCT(D2:D{e},E2:E{e})"])
    wk[f"B{e + 1}"].number_format = wk[f"C{e + 1}"].number_format = "0.0%"
    wk[f"D{e + 1}"].number_format = "0.00"
    wk[f"A{e + 3}"] = ("Portfolio volatility needs the full covariance matrix (it counts how holdings move together), "
                      "so it is computed in Python (qfp.rebalance.metrics) and pasted here.")
    wk[f"A{e + 3}"].font = NOTE

    # --- Proposal
    wq = wb.create_sheet("Proposal", 2)
    wq["A1"] = "Client request:"
    wq["B1"] = proposal.get("request", "")
    if proposal.get("feasible"):
        _header(wq, 3, ["Ticker", "Action", "Shares", "Notional $", "Change in weight (pts)", "Rationale"])
        for t in proposal["proposed_trades"]:
            wq.append([t["ticker"], t["action"], t["share_count"], t["notional_usd"],
                       round(t["percent_of_portfolio_delta"] * 100, 2), t["rationale"]])
        r = wq.max_row + 2
        _header(wq, r, ["Metric", "Before", "After"])
        for k, v in proposal["pre_post_metrics"].items():
            wq.append([k, v["pre"], v["post"]])
        r = wq.max_row + 2
        _header(wq, r, ["Constraint", "Limit", "After", "Buffer", "Pass"])
        for c in proposal["constraint_compliance_check"]:
            wq.append([c["constraint"], c["limit"], c["post"], c["buffer"], "PASS" if c["satisfied"] else "FAIL"])
        wq.append([])
        wq.append(["Rationale", proposal["one_paragraph_rationale"]])
    for ws, widths in [(wh, [8, 34, 22, 9, 12, 14, 14, 9, 11, 10]), (wk, [10, 14, 14, 14, 9, 12]),
                       (wq, [44, 10, 10, 12, 12, 90])]:
        for j, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(j)].width = w
    wh.freeze_panes = "B4"
    wb.save(path)
