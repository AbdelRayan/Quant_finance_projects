"""Project 8: forensic accounting fraud detector.

    python run.py                   demo: 15 fictional companies, reference answers for HVP/BRTA/NGF
    python run.py --llm             demo, but Claude writes the gap analysis (needs ANTHROPIC_API_KEY)
    python run.py --sec             real US companies from companies.json via SEC EDGAR (your Mac;
                                    set SEC_USER_AGENT="Your Name your@email")
    python run.py --sec --llm       ... plus Claude reads each 10-K MD&A
    python wirecard.py              the Wirecard test (see that file)

Outputs: outputs/<mode>/panel.csv, red_flags.csv, <company>_analysis.json; figures/<mode>/*.png
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from qfp import forensic as fx, forensic_llm as fl, forensic_viz as fv  # noqa: E402


def analyse_company(co, fin_co, model, sources, reference, use_llm, restat, out, figs, label):
    r = fx.ratios(fin_co, model)
    window = r.iloc[1:] if len(r) > 5 else r           # first year only serves as the Beneish base
    pj = fx.to_llm_panel(window, restat)
    if use_llm:
        answer = fl.analyse(label, pj, sources)
    elif reference and Path(reference).exists():
        answer = json.loads(Path(reference).read_text())
    else:
        answer = None
    res = {"company": co, "quant_score": fx.quant_risk_score(r)}
    if answer is not None:
        answer = fl.verify(answer, pj, sources)
        (out / f"{co}_analysis.json").write_text(json.dumps(answer, indent=1))
        fv.gap_cards(answer, label, figs / f"{co}_08_gaps.png")
        res.update(composite_risk_score=answer["composite_risk_score"], recommendation=answer["recommendation"],
                   gaps=answer["verification"]["gaps"], verified=answer["verification"]["passed"])
    plots = [(fv.m_score_parts, (window, label, figs / f"{co}_01_m_score.png"), {}),
             (fv.working_capital_days, (window, label, figs / f"{co}_02_days.png"), {}),
             (fv.cash_vs_profit, (fin_co, window, label), {"path": figs / f"{co}_03_cash_vs_profit.png"}),
             (fv.margins, (window, label, figs / f"{co}_04_margins.png"), {}),
             (fv.altman, (window, label, figs / f"{co}_05_altman.png"), {}),
             (fv.flag_timeline, (r, label, figs / f"{co}_06_flags.png"), {})]
    for f, args, kw in plots:
        try:   # a company with a missing line item (GE: no current assets) loses that figure only
            f(*args, **kw)
        except (IndexError, ValueError, KeyError) as e:
            print(f"{co}: {f.__name__} skipped ({type(e).__name__}: {e})")
    return res


def demo(use_llm: bool):
    fin = pd.read_csv(HERE / "data" / "demo_line_items.csv")
    meta = pd.read_csv(HERE / "data" / "demo_companies.csv").set_index("company")
    out, figs = HERE / "outputs" / "demo", HERE / "figures" / "demo"
    out.mkdir(parents=True, exist_ok=True)
    P = fx.panel(fin, meta["altman_model"].to_dict())
    P.round(4).to_csv(out / "panel.csv", index=False)
    pd.concat([fx.red_flags(g.set_index("year")).assign(company=c) for c, g in P.groupby("company")]) \
        .to_csv(out / "red_flags.csv", index=False)
    names = meta["name"].to_dict()
    window = P[P["year"] >= 2014]
    fv.m_score_heatmap(window, names, figs / "00_m_score_heatmap.png", highlight=("HVP", "BRTA"))
    fv.peer_scatter(P, 2018, names, highlight=("HVP", "BRTA"), path=figs / "00_peer_scatter.png")
    rows = []
    for co in ("HVP", "BRTA", "NGF"):
        sources = json.loads((HERE / "demo_text" / f"{co}.json").read_text())
        fin_co = fin[fin["company"] == co].drop(columns="company").set_index("year")
        rows.append(analyse_company(co, fin_co, meta.loc[co, "altman_model"], sources,
                                    HERE / "reference" / f"{co}_reference_output.json", use_llm, [], out, figs,
                                    f"{names[co]} ({co})"))
    fv.risk_scores(rows, figs / "09_risk_scores.png")
    print(pd.DataFrame(rows).to_string(index=False))


def sec(use_llm: bool):
    from qfp import sec_data as sd
    cfg = json.loads((HERE / "companies.json").read_text())
    out, figs = HERE / "outputs" / "sec", HERE / "figures" / "sec"
    out.mkdir(parents=True, exist_ok=True)
    cik_of = sd.ticker_ciks()
    frames, rows = [], []
    for c in cfg["companies"]:
        t = c["ticker"]
        cik = c.get("cik") or cik_of.get(t)
        if not cik:
            print(f"{t}: CIK not found, skipped")
            continue
        y0, y1 = c["years"]
        fin_co = sd.annual_line_items(cik).loc[y0 - 1: y1]        # one extra year as the Beneish base
        fin_co.to_csv(out / f"{t}_line_items.csv")
        frames.append(fin_co.reset_index().assign(company=t))
        restat = sd.restatements(cik)
        restat = restat[restat["fiscal_year"].between(y0 - 1, y1)]
        sources = []
        if use_llm:
            for y in range(y0, y1 + 1):
                try:
                    sources.append(sd.mdna_text(cik, y))
                except Exception as e:   # noqa: BLE001 - a missing year should not stop the run
                    print(f"{t} FY{y}: no MD&A ({e})")
        rows.append(analyse_company(t, fin_co, c.get("altman_model", "Z"), sources, None, use_llm and bool(sources),
                                    restat.astype(str).to_dict("records"), out, figs, f"{c['name']} ({t})"))
        print(rows[-1])
    fin = pd.concat(frames, ignore_index=True)
    P = fx.panel(fin, {c["ticker"]: c.get("altman_model", "Z") for c in cfg["companies"]})
    P.round(4).to_csv(out / "panel.csv", index=False)
    cases = tuple(c["ticker"] for c in cfg["companies"] if c["role"] == "case")
    names = {c["ticker"]: c["name"] for c in cfg["companies"]}
    P["rel_year"] = P["year"] - P["company"].map({c["ticker"]: c["years"][1] for c in cfg["companies"]})
    fv.m_score_heatmap(P.assign(year=P["rel_year"]).query("rel_year > -5"), names,
                       figs / "00_m_score_heatmap.png", highlight=cases)
    pd.DataFrame(rows).to_csv(out / "scores.csv", index=False)
    if any("composite_risk_score" in r for r in rows):
        fv.risk_scores([r for r in rows if "composite_risk_score" in r], figs / "09_risk_scores.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true", help="let Claude write the gap analysis")
    ap.add_argument("--sec", action="store_true", help="real US companies from SEC EDGAR")
    a = ap.parse_args()
    sec(a.llm) if a.sec else demo(a.llm)
