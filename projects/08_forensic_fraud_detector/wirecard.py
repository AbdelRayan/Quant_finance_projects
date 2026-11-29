"""The Wirecard test: would this detector have flagged Wirecard before it collapsed in June 2020?

Point-in-time rule: use only what was public before the collapse, i.e. the annual reports for
2014-2018 (the 2019 report was never signed off; EY refused because EUR 1.9bn of cash in trustee
accounts did not exist).

Steps
  python wirecard.py --key-figures   step 1 (works anywhere): the headline numbers Wirecard printed
                                     on page 1 of each report, from data/wirecard_key_figures.csv
  python wirecard.py --download      step 2 (your Mac): download the 2014-2018 annual reports (PDF)
                                     and save their text + management-report sections
  (fill data/wirecard_line_items.csv from the statements in those reports; every cell needs the
   page it came from in data/wirecard_line_items_sources.csv)
  python wirecard.py [--llm]         step 3: full ratio panel, Beneish, Altman Z'', flags, figures,
                                     and (with --llm) Claude reads the management reports
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from qfp import forensic as fx, forensic_llm as fl, forensic_viz as fv  # noqa: E402

DATA, OUT, FIGS = HERE / "data" / "wirecard", HERE / "outputs" / "wirecard", HERE / "figures" / "wirecard"
URL = "https://wirecard.com/wp-content/uploads/2020/12/Annual-Report-{year}.pdf"
YEARS = range(2014, 2019)
PUBLISHED = {2014: "2015-04", 2015: "2016-04-07", 2016: "2017-04-06", 2017: "2018-04-05", 2018: "2019-04-25"}


# ------------------------------------------------------------------ step 1
def key_figures():
    import matplotlib.pyplot as plt
    k = pd.read_csv(HERE / "data" / "wirecard_key_figures.csv").set_index("year")
    k["revenue_growth"] = k["revenue"].pct_change()
    k["asset_growth"] = k["total_assets"].pct_change()
    k["cfo_adj_to_ebitda"] = k["cfo_adjusted"] / k["ebitda"]
    k["cfo_adj_to_net_income"] = k["cfo_adjusted"] / k["net_income"]
    k["ebitda_margin"] = k["ebitda"] / k["revenue"]
    k["asset_turnover"] = k["revenue"] / k["total_assets"]
    OUT.mkdir(parents=True, exist_ok=True)
    k.round(4).to_csv(OUT / "key_figure_ratios.csv")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.6))
    x = list(k.index)
    for col, lab, c in [("revenue", "Revenue", fv.GREY), ("ebitda", "EBITDA (operating profit before D&A)", fv.ORANGE),
                        ("cfo_adjusted", "Operating cash flow, 'adjusted' by Wirecard", fv.BLUE)]:
        a1.plot(x, k[col], color=c, lw=2, marker="o", ms=7, mec="white", mew=1.5, label=lab)
        a1.annotate(f"{k[col].iloc[-1]:,.0f}", (x[-1], k[col].iloc[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9)
    fv._years(a1, x)
    a1.set_ylabel("EUR million")
    a1.legend(frameon=False, fontsize=8.5, loc="upper left")
    fv._clean(a1)
    fv._title(a1, "Wirecard as it reported itself, 2014-2018", "Headline numbers from page 1 of each annual report.")
    for col, lab, c in [("cfo_adj_to_ebitda", "'Adjusted' cash flow / EBITDA", fv.BLUE),
                        ("asset_turnover", "Revenue / total assets (asset turnover)", "#7a5bd6")]:
        a2.plot(x, k[col], color=c, lw=2, marker="o", ms=7, mec="white", mew=1.5, label=lab)
        for xi, v in zip(x, k[col]):
            a2.annotate(f"{v:.2f}", (xi, v), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8.5)
    fv._years(a2, x)
    a2.set_ylim(0, 1.2)
    a2.legend(frameon=False, fontsize=8.5, loc="lower left")
    fv._clean(a2)
    fv._title(a2, "The headline ratios look healthy", "'Adjusted' cash flow is Wirecard's own definition; step 3 uses the full cash-flow statement.")
    fig.tight_layout()
    fv._save(fig, FIGS / "01_key_figures.png")
    print(k[["revenue_growth", "asset_growth", "ebitda_margin", "cfo_adj_to_ebitda", "cfo_adj_to_net_income",
             "asset_turnover"]].round(3).to_string())


# ------------------------------------------------------------------ step 2
def download():
    from pypdf import PdfReader
    (DATA / "pdf").mkdir(parents=True, exist_ok=True)
    (DATA / "text").mkdir(parents=True, exist_ok=True)
    for y in YEARS:
        pdf = DATA / "pdf" / f"Annual-Report-{y}.pdf"
        if not pdf.exists():
            try:
                pdf.write_bytes(urlopen(Request(URL.format(year=y), headers={"User-Agent": "Mozilla/5.0"}),
                                        timeout=120).read())
            except Exception as e:  # noqa: BLE001
                print(f"{y}: download failed ({e}); save the PDF by hand as {pdf}")
                continue
        pages = [p.extract_text() or "" for p in PdfReader(pdf).pages]
        text = "\n\n".join(f"[page {i + 1}]\n{t}" for i, t in enumerate(pages))
        (DATA / "text" / f"AR{y}.txt").write_text(text)
        mr = management_report(text)
        (DATA / "text" / f"AR{y}_management_report.txt").write_text(mr)
        print(f"{y}: {len(pages)} pages, management report {len(mr):,} characters")


def management_report(text: str) -> str:
    """From the start of the (combined/group) management report to the financial statements."""
    starts = [m.start() for m in re.finditer(r"(?i)(combined|group)\s+management\s+report", text)]
    best = ""
    for s in starts:
        m = re.search(r"(?i)consolidated\s+(financial\s+statements|balance\s+sheet)", text[s + 5000:])
        seg = text[s: s + 5000 + m.start()] if m else ""
        best = seg if len(seg) > len(best) else best
    return best


def sources() -> list[dict]:
    out = []
    for y in YEARS:
        f = DATA / "text" / f"AR{y}_management_report.txt"
        if f.exists():
            out.append({"id": f"Wirecard Annual Report {y}, management report", "kind": "annual report",
                        "date": PUBLISHED[y], "text": f.read_text()})
    return out


# ------------------------------------------------------------------ step 3
def full(use_llm: bool):
    li = HERE / "data" / "wirecard_line_items.csv"
    fin = pd.read_csv(li).set_index("year")
    need = ["revenue", "cogs", "net_income", "cfo", "receivables", "total_assets", "current_assets",
            "current_liabilities", "ppe"]
    if fin[need].isna().any().any():
        missing = fin[need].isna().sum()
        raise SystemExit(f"Fill {li.name} first (from the PDFs). Missing cells: {missing[missing > 0].to_dict()}")
    r = fx.ratios(fin, "Z''")
    window = r.loc[2014:]
    OUT.mkdir(parents=True, exist_ok=True)
    r.round(4).to_csv(OUT / "panel.csv")
    fx.red_flags(r).to_csv(OUT / "red_flags.csv", index=False)
    label = "Wirecard"
    fv.m_score_parts(window, label, FIGS / "02_m_score.png")
    fv.working_capital_days(window, label, FIGS / "03_days.png")
    fv.cash_vs_profit(fin, window, label, unit="EUR m", path=FIGS / "04_cash_vs_profit.png")
    fv.margins(window, label, FIGS / "05_margins.png")
    fv.altman(window, label, FIGS / "06_altman.png")
    fv.flag_timeline(r, label, FIGS / "07_flags.png")
    print(window[["dso", "cash_conversion", "accruals_ratio", "m_score", "altman_z"]].round(2).to_string())
    print("numbers-only score:", fx.quant_risk_score(r))
    if use_llm:
        src = sources()
        if not src:
            raise SystemExit("Run --download first (management-report text is needed)")
        pj = fx.to_llm_panel(window)
        ans = fl.verify(fl.analyse("Wirecard AG (payments, Germany, IFRS, EUR m)", pj, src), pj, src)
        (OUT / "analysis.json").write_text(json.dumps(ans, indent=1))
        fv.gap_cards(ans, label, FIGS / "08_gaps.png")
        print(fl.gaps_table(ans).to_string())
        print("composite:", ans["composite_risk_score"], ans["recommendation"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-figures", action="store_true")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--llm", action="store_true")
    a = ap.parse_args()
    key_figures() if a.key_figures else download() if a.download else full(a.llm)
