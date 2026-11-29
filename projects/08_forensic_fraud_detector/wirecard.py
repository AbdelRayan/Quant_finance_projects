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
        pages = page_texts(pdf, y)
        text = "\n\n".join(f"[page {i + 1}]\n{t}" for i, t in enumerate(pages))
        (DATA / "text" / f"AR{y}.txt").write_text(text)
        mr = management_report(text)
        (DATA / "text" / f"AR{y}_management_report.txt").write_text(mr)
        print(f"{y}: {len(pages)} pages, management report {len(mr):,} characters")


# The 2018 PDF embeds an Arial subset whose digit glyphs have no Unicode mapping, so plain text
# extraction drops every digit (e.g. "Total assets  ,   .  "). Glyph id -> digit, learned from the
# statement of financial position and income statement (pages 118-120) and checked against the
# rendered page images: every total there re-adds.
GLYPH_DIGITS = {2018: {"Arial": {51: "0", 1: "1", 24: "2", 30: "3", 36: "4", 37: "5", 31: "6", 25: "7",
                                 34: "8", 49: "9"}}}


def page_texts(pdf: Path, year: int) -> list[str]:
    """Text of each page. pypdf by default; PyMuPDF with digit-glyph repair where GLYPH_DIGITS has a map."""
    if year not in GLYPH_DIGITS:
        from pypdf import PdfReader
        return [p.extract_text() or "" for p in PdfReader(pdf).pages]
    import pymupdf
    fix, out = GLYPH_DIGITS[year], []
    for page in pymupdf.open(pdf):
        # unmapped glyphs, keyed by font and position, from the low-level text trace
        lost = {(sp["font"], round(c[2][0], 1), round(c[2][1], 1)): c[1]
                for sp in page.get_texttrace() if sp["font"] in fix for c in sp["chars"] if c[0] == 0xFFFD}
        lines = []
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                s = ""
                for sp in ln["spans"]:
                    for ch in sp["chars"]:
                        gid = lost.get((sp["font"], round(ch["origin"][0], 1), round(ch["origin"][1], 1)))
                        s += fix[sp["font"]].get(gid, ch["c"]) if gid is not None else ch["c"]
                lines.append(s)
        out.append("\n".join(lines))
    return out


def management_report(text: str) -> str:
    """The (group/combined) management report: from the first page whose running header names it
    (after the contents pages) to the page before the consolidated balance sheet."""
    parts = re.split(r"\n\n\[page (\d+)\]\n", "\n\n" + text)
    pages = {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}
    fin = [p for p, t in pages.items()
           if re.search(r"(?im)^\s*consolidated (balance sheet|statement of financial position)\s*(–|-)?\s*assets", t)]
    if not fin:
        return ""
    hits = [p for p, t in pages.items() if 15 <= p < fin[0] and re.search(r"(?i)management\s+report", t[:400])]
    if not hits:
        return ""
    return "\n\n".join(f"[page {p}]\n{pages[p]}" for p in range(min(hits) - 1, fin[0]) if p in pages)


def sources(end: int = max(YEARS)) -> list[dict]:
    out = []
    for y in YEARS:
        if y > end:
            continue
        f = DATA / "text" / f"AR{y}_management_report.txt"
        if f.exists():
            out.append({"id": f"Wirecard Annual Report {y}, management report", "kind": "annual report",
                        "date": PUBLISHED[y], "text": f.read_text()})
    return out


# ------------------------------------------------------------------ step 3
def full(use_llm: bool, in_session: bool = False):
    li = HERE / "data" / "wirecard_line_items.csv"
    fin = pd.read_csv(li).set_index("year")
    need = ["revenue", "cogs", "net_income", "cfo", "receivables", "total_assets", "current_assets",
            "current_liabilities", "ppe"]
    if fin[need].isna().any().any():
        missing = fin[need].isna().sum()
        raise SystemExit(f"Fill {li.name} first (from the PDFs). Missing cells: {missing[missing > 0].to_dict()}")
    r = fx.ratios(fin, "Z''")
    r.attrs["fin"] = fin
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
    b = like_for_like(fin)
    rb = fx.ratios(b, "Z''")
    rb.attrs["fin"] = b
    rb.round(4).to_csv(OUT / "panel_like_for_like.csv")
    fx.red_flags(rb).to_csv(OUT / "red_flags_like_for_like.csv", index=False)
    pit = point_in_time({"as printed": fin, "like-for-like": b})
    pit.to_csv(OUT / "point_in_time.csv", index=False)
    print(pit.to_string(index=False))
    if use_llm or in_session:
        for end in (2016, 2017, 2018):   # point in time: panel and reports up to `end` only
            src = sources(end)
            if not src:
                raise SystemExit("Run --download first (management-report text is needed)")
            pj = llm_panel(r, rb, end)
            sfx = "" if end == 2018 else f"_to{end}"
            if in_session:   # answer written in a Claude Code session, no API call
                f = HERE / "labels" / f"wirecard_claude_in_session{sfx}.json"
                raw = json.loads(f.read_text())
                ans = fl.verify({k: v for k, v in raw.items() if k not in ("checks", "verification")}, pj, src)
                ans = {**{k: raw[k] for k in raw if k.startswith("_")}, **ans}
                f.write_text(json.dumps(ans, indent=1, ensure_ascii=False))
            else:
                ans = fl.verify(fl.analyse("Wirecard AG (payments, Germany, IFRS, EUR m)", pj, src), pj, src)
                (OUT / f"analysis{sfx}.json").write_text(json.dumps(ans, indent=1))
            if end == 2018:
                fv.gap_cards(ans, label, FIGS / "08_gaps.png")
            print(f"--- narrative check, reports up to {end}")
            print(fl.gaps_table(ans)[["gap_id", "pattern", "severity", "passed", "problems"]].to_string())
            print("composite:", ans["composite_risk_score"], ans["recommendation"], ans["verification"])


def llm_panel(r: pd.DataFrame, rb: pd.DataFrame, end: int) -> dict:
    """The LLM's numbers: as-printed panel 2014..end plus the like-for-like variant (same years)."""
    pj = fx.to_llm_panel(fx.ratios(r.attrs["fin"].loc[:end], "Z''").loc[2014:])
    lfl = fx.to_llm_panel(fx.ratios(rb.attrs["fin"].loc[:end], "Z''").loc[2014:])
    pj["variants"] = {"like_for_like": {"definition": like_for_like.__doc__.split("\n\n")[1].strip(),
                                        "years": lfl["years"], "rule_flags": lfl["rule_flags"]}}
    return pj


def like_for_like(fin: pd.DataFrame) -> pd.DataFrame:
    """Sensitivity: the same items on one definition across the years.

    From 2015 Wirecard split 'receivables of the acquiring business' (money due from card schemes and
    acquiring partners, passed on to merchants) out of trade receivables, and from 2016 its operating
    cash flow includes the change in banking customer deposits. Here: receivables = trade and other
    receivables only, payables = trade payables only, cfo = cash flow before banking operations
    (2016-2018; 2014-2015 had no banking line). 2013 has no split, so 2014 has no DSRI or M-Score.
    """
    s = pd.read_csv(HERE / "data" / "wirecard_line_items_sources.csv")
    get = lambda item: s[s["item"] == item].groupby("year")["value"].sum()
    b = fin.copy()
    b["receivables"], b["payables"] = get("receivables_trade_other_only"), get("payables_trade_only")
    cb = get("cfo_before_banking")
    b.loc[cb.index, "cfo"] = cb
    return b


def point_in_time(variants: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """What the numbers said with only the reports public at the time (windows ending 2016, 2017, 2018).

    Each year's values come from that year's own report, so a truncated window is what an analyst had.
    """
    rows = []
    for name, fin in variants.items():
        for end in (2016, 2017, 2018):
            r = fx.ratios(fin.loc[:end], "Z''")
            f = fx.red_flags(r)
            for y in range(2014, end + 1):
                row = r.loc[y]
                rows.append({"spec": name, "window_end": end, "year": y, "dso": round(row["dso"], 1),
                             "cash_conversion": round(row["cash_conversion"], 2),
                             "accruals_ratio": round(row["accruals_ratio"], 3),
                             "m_score": round(row["m_score"], 2), "altman_z2": round(row["altman_z"], 2),
                             "rules_fired": "; ".join(f.loc[f["year"] == y, "rule"]) or "none",
                             "numbers_only_score": fx.quant_risk_score(r) if y == end else None})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-figures", action="store_true")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--in-session", action="store_true",
                    help="verify the answers in labels/wirecard_claude_in_session*.json (written in a Claude "
                         "Code session from the same prompt) instead of calling the API")
    a = ap.parse_args()
    key_figures() if a.key_figures else download() if a.download else full(a.llm, a.in_session)
