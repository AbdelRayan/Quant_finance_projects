"""Project 9: investment memo generator.

    python run.py NVDA                 data + valuation + Claude memo + checks + HTML/PDF
    python run.py NVDA --no-llm        data, valuation and charts only (no API call)
    python run.py NVDA --runs 3        consistency test: 3 memos, is the Draft view stable?
    python run.py NVDA --no-filing     hallucination test: FILING_TEXT removed
    python run.py NVDA --audit         check 10 memo numbers against the 10-K documents themselves

Needs SEC_USER_AGENT (name + email, SEC rule) and, for the memo, ANTHROPIC_API_KEY.
Educational project. Not investment advice.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from qfp import llm, memo as mm, sec_data as sd  # noqa: E402
from qfp.rates import risk_free_rate  # noqa: E402

OUT = HERE / "outputs"
PEERS = json.loads((HERE / "peers.json").read_text())
# prompt.md is the memo prompt as written; the contract only fixes how sources are spelled so code can check them.
SYSTEM = (HERE / "prompt.md").read_text() + "\n" + (HERE / "output_contract.md").read_text()
DISCLAIMER = "Educational project. Not investment advice."
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _js(o):
    """JSON fallback: numpy numbers as numbers (not strings), anything else as text."""
    import numpy as np
    return o.item() if isinstance(o, np.generic) else str(o)


# --------------------------------------------------------------------------- data
def market(ticker: str) -> dict:
    import yfinance as yf
    info = yf.Ticker(ticker).info
    return {"price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "market_cap_musd": round(info["marketCap"] / 1e6, 1),
            "shares_outstanding_m": round(info["sharesOutstanding"] / 1e6, 1),
            "beta": info.get("beta"),
            "week52_low": info.get("fiftyTwoWeekLow"), "week52_high": info.get("fiftyTwoWeekHigh"),
            "currency": info.get("currency"), "as_of": dt.date.today().isoformat(), "source": "Yahoo Finance via yfinance"}


def latest_fy(ticker: str, ciks: dict) -> dict:
    fin = mm.financials(sd.company_facts(ciks[ticker]), years=1)
    row, end = fin.iloc[-1], fin.index[-1]
    m = 1e6
    return {"ticker": ticker, "fiscal_year_end": f"{end:%Y-%m-%d}", "revenue": round(row["revenue"] / m, 1),
            "net_income": round(row["net_income"] / m, 1),
            "net_debt": round((0 if pd.isna(row["debt"]) else row["debt"]) / m - row["cash"] / m, 1)}


def build_inputs(ticker: str) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    ciks = sd.ticker_ciks()
    cik = ciks[ticker]
    facts = sd.company_facts(cik)
    fin = mm.financials(facts)
    t = mm.table(fin)
    mk = market(ticker)
    rf, rf_date = risk_free_rate()

    last = t.iloc[-1]
    fy_last, fy_first = t.index[-1], t.index[0]
    years = len(t) - 1
    rev_cagr = mm.cagr(t["revenue"].iloc[0], t["revenue"].iloc[-1], years)
    fcf_cagr = mm.cagr(t["free_cash_flow"].iloc[0], t["free_cash_flow"].iloc[-1], years)
    base_g = min(max(rev_cagr if rev_cagr is not None else 0.05, mm.GROWTH_CLIP[0]), mm.GROWTH_CLIP[1])
    raw_beta = mk["beta"] if mk["beta"] else 1.0
    beta = round(mm.adjusted_beta(raw_beta), 3)
    debt = 0.0 if pd.isna(last["debt"]) else float(last["debt"])
    w = mm.wacc(rf, beta, mk["market_cap_musd"], debt)
    sc = mm.scenarios(base_g, w["wacc"])
    net_debt, shares = float(last["net_debt"]), mk["shares_outstanding_m"]
    fcf_latest = float(last["free_cash_flow"])
    fcf_norm = mm.normalised_fcf(t)
    fcf0 = fcf_norm
    start = {"bear": min(fcf_latest, fcf_norm), "base": fcf_norm, "bull": fcf_norm}
    dcf = {k: {**{p: round(float(v), 4) for p, v in s.items()}, "fcf0_musd": round(start[k], 1),
               "value_per_share": round(float(mm.dcf_per_share(start[k], net_debt=net_debt, shares=shares, **s)), 2)}
           for k, s in sc.items()}
    sens = mm.sensitivity(fcf0, net_debt, shares, base_g, w["wacc"])

    peers = [latest_fy(p, ciks) | {"market_cap": market(p)["market_cap_musd"]} for p in PEERS[ticker]["peers"]]
    comps = mm.peer_multiples(peers)
    implied = mm.implied_prices(comps["stats"], float(last["revenue"]), float(last["net_income"]), net_debt, shares)
    price = mk["price"]
    own_ev = mk["market_cap_musd"] + net_debt

    tenk = sd.latest_10k(cik)
    text = mm.filing_sections(tenk["text"])

    inputs = {
        "COMPANY_DATA": {
            "ticker": ticker, "name": PEERS[ticker]["name"], "units": "USD millions; *_pct in percent",
            "fiscal_year_ends": t.attrs["period_ends"], **mm.by_metric(t),
            "data_gaps": mm.data_gaps(fin) or "none found",
            "revenue_cagr_pct": {f"{fy_first}-{fy_last}": round(rev_cagr * 100, 1) if rev_cagr else None},
            "fcf_cagr_pct": {f"{fy_first}-{fy_last}": round(fcf_cagr * 100, 1) if fcf_cagr else None},
            "market": mk,
            "current_ev_sales": round(own_ev / float(last["revenue"]), 2),
            "current_pe": round(mk["market_cap_musd"] / float(last["net_income"]), 1) if last["net_income"] > 0 else None,
            "source": f"SEC EDGAR XBRL company facts (CIK {cik}), latest filed values; market data {mk['source']}",
        },
        "VALUATION": {
            "method_note": "All valuation computed in Python. DCF: 5 years of FCF growth, Gordon terminal value, minus net debt, divided by shares outstanding.",
            "fcf_latest_musd": fcf_latest, "fcf_normalised_musd": round(fcf_norm, 1),
            "fcf_normalised_rule": "median free-cash-flow margin of the 5 years x latest revenue (smooths one-off years); the bear case starts from the lower of latest and normalised FCF",
            "net_debt_musd": net_debt, "shares_outstanding_m": shares,
            "risk_free_rate_pct": round(rf * 100, 2), "risk_free_rate_date": rf_date,
            "beta_raw_yahoo_5y_monthly": raw_beta, "beta_adjusted": beta, "equity_risk_premium_pct": mm.ERP * 100,
            "cost_of_equity_pct": round(w["cost_of_equity"] * 100, 2), "wacc_base_pct": round(w["wacc"] * 100, 2),
            "base_growth_rule": f"revenue CAGR {fy_first}-{fy_last} clipped to 2%-20%",
            "dcf": dcf,
            "current_price": price,
            "upside_to_base_pct": round((dcf["base"]["value_per_share"] / price - 1) * 100, 1),
            "implied_growth_at_current_price_pct": (None if (ig := mm.implied_growth(price, fcf0, net_debt, shares, w["wacc"])) is None
                                                    else round(ig * 100, 1)),
            "implied_growth_note": "reverse DCF: 5-year FCF growth that makes the base-WACC DCF equal the current price (terminal 2.5%)",
            "peer_table": comps["peers"], "peer_stats": comps["stats"],
            "implied_price_from_peers": implied,
            "sensitivity_wacc_axis_pct": [round(float(x.rstrip("%")), 1) for x in sens.index],
            "sensitivity_growth_axis_pct": [round(float(x.rstrip("%")), 1) for x in sens.columns],
            "sensitivity_value_per_share": {"rows_wacc_cols_growth": True,
                                            **{r: {c: (None if pd.isna(v) else round(float(v), 2)) for c, v in row.items()}
                                               for r, row in sens.iterrows()}},
        },
        "FILING_TEXT": {"source": f"10-K filed {tenk['filed']} for period ending {tenk['period_end']}",
                        "url": tenk["url"], **text},
    }
    return inputs, t, sens


# --------------------------------------------------------------------------- charts
def charts(ticker: str, inputs: dict, t: pd.DataFrame, out: Path):
    import matplotlib.pyplot as plt
    out.mkdir(parents=True, exist_ok=True)
    # revenue and margins
    fig, a1 = plt.subplots(figsize=(8.5, 4.2))
    x = list(t.index)
    a1.bar(x, t["revenue"] / 1e3, color="#c9d3e0", label="Revenue (USD bn, left)")
    a1.set_ylabel("Revenue, USD bn")
    a2 = a1.twinx()
    for c, lab, col in [("operating_margin_pct", "Operating margin", "#2a78d6"),
                        ("net_margin_pct", "Net margin", "#7a5bd6"), ("fcf_margin_pct", "Free-cash-flow margin", "#e08a2c")]:
        a2.plot(x, t[c], marker="o", color=col, lw=2, label=lab + " (%, right)")
    a2.set_ylabel("Margin, %")
    h1, l1 = a1.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    a1.legend(h1 + h2, l1 + l2, fontsize=8, frameon=False, loc="upper left")
    for a in (a1, a2):
        a.spines[["top"]].set_visible(False)
    a1.set_title(f"{ticker}: revenue and margins, last 5 fiscal years (SEC filings)", loc="left", fontsize=10)
    fig.text(0.01, 0.01, "How to read: bars = revenue in USD bn; lines = how much of each dollar of revenue ends as "
             "operating profit, net profit and free cash flow.", fontsize=7.5, color="#555")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out / "revenue_margins.png", dpi=150)
    plt.close(fig)

    # football field
    v = inputs["VALUATION"]
    mk = inputs["COMPANY_DATA"]["market"]
    bars = [("DCF (bear to bull)", v["dcf"]["bear"]["value_per_share"], v["dcf"]["bull"]["value_per_share"],
             v["dcf"]["base"]["value_per_share"])]
    for k, lab in (("ev_sales", "Peer EV/Sales (25th-75th pct)"), ("pe", "Peer P/E (25th-75th pct)")):
        if k in v["implied_price_from_peers"]:
            ip = v["implied_price_from_peers"][k]
            bars.append((lab, ip["p25"], ip["p75"], ip["median"]))
    if mk["week52_low"]:
        bars.append(("52-week trading range", mk["week52_low"], mk["week52_high"], None))
    fig, ax = plt.subplots(figsize=(8.5, 0.75 * len(bars) + 1.6))
    for i, (lab, lo, hi, mid) in enumerate(bars):
        lo, hi = min(lo, hi), max(lo, hi)
        ax.barh(i, hi - lo, left=lo, color="#9fb6d6", height=0.5)
        ax.text(lo, i + 0.33, f"{lo:,.0f}", ha="center", fontsize=7.5)
        ax.text(hi, i + 0.33, f"{hi:,.0f}", ha="center", fontsize=7.5)
        if mid is not None:
            ax.plot([mid, mid], [i - 0.25, i + 0.25], color="#1f3a5f", lw=2)
    ax.axvline(v["current_price"], color="#e34d4d", ls="--", lw=1.5)
    ax.text(v["current_price"], -0.55, f" price {v['current_price']:,.2f}", color="#e34d4d", fontsize=8, ha="left", va="bottom")
    ax.set_yticks(range(len(bars)), [b[0] for b in bars])
    ax.invert_yaxis()
    ax.set_xlabel("USD per share")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"{ticker}: valuation football field", loc="left", fontsize=10)
    fig.text(0.01, 0.01, "How to read: each bar is the low-to-high value per share from one method; dark tick = base "
             "case or peer median; red dashed line = current price.", fontsize=7.5, color="#555")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "football_field.png", dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------- memo + render
def write_memo(inputs: dict) -> str:
    return llm.ask(SYSTEM, inputs, max_tokens=16_000)


def verify(memo_md: str, inputs: dict) -> dict:
    cites = mm.check_citations(memo_md, inputs)
    # durations ("52-week range", "6-9 months") are not data points
    unsupported = llm.check_numbers(re.sub(r"\b\d+(?:[–-]\d+)?[- ](?:week|day|month|year)s?\b", " ", memo_md), inputs)
    quotes = re.findall(r"[\"“]([^\"”]{12,300})[\"”]", memo_md)
    ft = inputs.get("FILING_TEXT")
    src = " ".join(v for v in ft.values() if isinstance(v, str)) if isinstance(ft, dict) else ""
    qchk = llm.check_quotes(quotes, src) if quotes else []
    return {"structure": mm.structure(memo_md), "unsupported_numbers": unsupported,
            "quotes": qchk, "quotes_found": f"{sum(q['found'] for q in qchk)}/{len(qchk)}",
            "citations": cites,
            "citation_summary": pd.Series([c["status"] for c in cites]).value_counts().to_dict()}


def render(ticker: str, memo_md: str, inputs: dict, t: pd.DataFrame, sens: pd.DataFrame, out: Path, tag: str = ""):
    import markdown
    cd = inputs["COMPANY_DATA"]
    tbl = t[["revenue", "revenue_growth_pct", "operating_margin_pct", "net_margin_pct", "free_cash_flow",
             "cash_conversion_pct", "net_debt"]].rename(columns={
        "revenue": "Revenue (USD m)", "revenue_growth_pct": "Growth %", "operating_margin_pct": "Op. margin %",
        "net_margin_pct": "Net margin %", "free_cash_flow": "FCF (USD m)", "cash_conversion_pct": "FCF / net income %",
        "net_debt": "Net debt (USD m)"})
    peer = pd.DataFrame(inputs["VALUATION"]["peer_table"])[["ticker", "fiscal_year_end", "revenue", "net_income",
                                                            "market_cap", "ev_sales", "pe"]]
    # source tags stay in the text but are set small and grey, so the memo reads like a memo
    shown = mm.CITE.sub(lambda m: f'<span class="src">[{m.group(1)}]</span>', memo_md)
    body = markdown.markdown(shown, extensions=["tables"])
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{cd['name']} ({ticker}) first-draft memo</title>
<style>body{{font-family:-apple-system,Helvetica,Arial,sans-serif;max-width:860px;margin:28px auto;color:#1d1d1f;font-size:14px;line-height:1.45}}
h1{{font-size:22px;margin-bottom:2px}} h2{{font-size:16px;border-bottom:1px solid #c9d3e0;padding-bottom:3px;margin-top:22px;color:#1f3a5f}}
.meta{{color:#555;font-size:12px}} .disc{{background:#fff4e5;padding:6px 10px;border-radius:4px;font-size:12px}}
table{{border-collapse:collapse;font-size:12px;margin:8px 0}} td,th{{border:1px solid #ddd;padding:3px 7px;text-align:right}} th{{background:#f2f5f9}}
img{{max-width:100%}} code{{font-size:11px}} .src{{color:#8a8f98;font-size:9px;word-break:break-all}}
td .src{{display:block}}</style></head><body>
<h1>{cd['name']} ({ticker}): first-draft investment memo</h1>
<div class="meta">Date: {dt.date.today().isoformat()} · Financials: SEC EDGAR XBRL ({cd['source'].split('(')[1].split(')')[0]}); 10-K: <a href="{inputs['FILING_TEXT'].get('url','')}">{inputs['FILING_TEXT'].get('source','')}</a> ·
Market data: Yahoo Finance ({cd['market']['as_of']}) · Risk-free rate: FRED DGS10 {inputs['VALUATION']['risk_free_rate_pct']}% ({inputs['VALUATION']['risk_free_rate_date']})</div>
<p class="disc"><b>{DISCLAIMER}</b> Draft written by a language model from the inputs below; every number is checked by code against those inputs.</p>
{body}
<h2>Appendix A: 5-year financials (USD m, from SEC filings)</h2>{tbl.to_html(float_format=lambda v: f"{v:,.1f}", na_rep="n/a")}
<img src="revenue_margins.png">
<h2>Appendix B: valuation (computed in Python)</h2>
<img src="football_field.png">
<p>DCF value per share by WACC (rows) and 5-year growth (columns), terminal growth 2.5%, from normalised FCF:</p>{sens.to_html(float_format=lambda v: f"{v:,.2f}", na_rep="n/a")}
<p>Peers on their own latest fiscal year (USD m):</p>{peer.to_html(index=False, float_format=lambda v: f"{v:,.2f}", na_rep="n/a")}
<p class="meta">Assumptions: equity risk premium {mm.ERP*100:.1f}%, beta {inputs['VALUATION']['beta_adjusted']} (Blume-adjusted from {inputs['VALUATION']['beta_raw_yahoo_5y_monthly']}), pre-tax cost of debt = risk-free + {mm.DEBT_SPREAD*100:.0f} pt, tax {mm.TAX*100:.0f}%,
base growth = {inputs['VALUATION']['base_growth_rule']}; starting FCF = {inputs['VALUATION']['fcf_normalised_rule']}; bear = base -6 pts, WACC +1 pt, terminal 2.0%; bull = base +6 pts (max 30%), WACC -0.5 pt, terminal 3.0%.</p>
</body></html>"""
    f = out / f"memo{tag}.html"
    f.write_text(html)
    if Path(CHROME).exists():
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={out / f'memo{tag}.pdf'}", f.as_uri()], capture_output=True, timeout=120)
    return f


# --------------------------------------------------------------------------- audit
def audit(ticker: str, inputs: dict, memo_md: str, n: int = 10) -> list[dict]:
    """Ten USD-million figures the memo cites from COMPANY_DATA, each looked up in the 10-K of its year."""
    cik = sd.ticker_ciks()[ticker]
    cd = inputs["COMPANY_DATA"]
    money = ["revenue", "operating_income", "net_income", "op_cash_flow", "capex", "cash", "debt"]
    picked = []
    for c in mm.CITE.findall(memo_md):
        m = re.match(r"COMPANY_DATA\.(\w+)\s+(FY\d{4})", c.strip())
        if m and m.group(1) in money and (m.group(1), m.group(2)) not in picked:
            picked.append((m.group(1), m.group(2)))
    for fy in reversed(list(cd["revenue"])):       # top up with the latest years if the memo cites fewer
        for k in money:
            if len(picked) >= n:
                break
            if (k, fy) not in picked and cd[k].get(fy) is not None:
                picked.append((k, fy))
    rows, docs = [], {}
    for k, fy in picked[:n]:
        end = cd["fiscal_year_ends"][fy]
        if end not in docs:
            try:
                docs[end] = sd.tenk_for_period(cik, end)
            except LookupError:
                docs[end] = None
        doc = docs[end]
        val = cd[k][fy]
        hit = mm.find_in_10k(val, doc["text"]) if doc else None
        rows.append({"item": k, "fiscal_year": fy, "value_musd": val, "cited_in_memo": (k, fy) in picked[:n] and
                     f"COMPANY_DATA.{k} {fy}" in memo_md, "found_in_10k_as": hit, "match": hit is not None,
                     "10k": doc["url"] if doc else None})
    return rows


def reverify():
    """Re-run the code checks on every saved memo (no API calls); keeps the 10-K audit."""
    for f in sorted(OUT.glob("*/memo*.md")):
        inputs = json.loads((f.parent / "inputs.json").read_text())
        if "nofiling" in f.stem:
            inputs["FILING_TEXT"] = "Not provided"
        cf = f.parent / f.name.replace("memo", "checks").replace(".md", ".json")
        old = json.loads(cf.read_text()) if cf.exists() else {}
        chk = verify(f.read_text(), inputs)
        if "audit_10k" in old:
            chk["audit_10k"] = old["audit_10k"]
        cf.write_text(json.dumps(chk, indent=1, default=_js))
        full = json.loads((f.parent / "inputs.json").read_text())
        t = pd.read_csv(f.parent / "financials.csv", index_col=0)
        sens = pd.read_csv(f.parent / "sensitivity.csv", index_col=0)
        if f.stem == "memo":
            charts(f.parent.name, full, t, f.parent)
        render(f.parent.name, f.read_text(), full, t, sens, f.parent, f.stem.replace("memo", ""))


def summary():
    """outputs/summary.json + .md: the numbers the README reports."""
    rows = []
    for d in sorted(p for p in OUT.iterdir() if p.is_dir()):
        for cf in sorted(d.glob("checks*.json")):
            c = json.loads(cf.read_text())
            cs = c["citation_summary"]
            n_num = sum(cs.get(k, 0) for k in ("ok", "mismatch"))
            rows.append({"ticker": d.name, "run": "main" if cf.stem == "checks" else cf.stem.replace("checks_", ""),
                         "draft_view": c["structure"]["draft_view"], "words": c["structure"]["words"],
                         "sections_ok": c["structure"]["sections_ok"],
                         "numeric_citations_ok": f"{cs.get('ok', 0)}/{n_num}",
                         "unresolved_citations": cs.get("unresolved", 0),
                         "numbers_not_in_inputs": len(c["unsupported_numbers"]), "quotes_found": c["quotes_found"],
                         "not_provided": c["structure"]["not_provided"],
                         "audit_10k": (f"{sum(r['match'] for r in c['audit_10k'])}/{len(c['audit_10k'])}"
                                       if "audit_10k" in c else "")})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "summary.csv", index=False)
    print(df.to_string(index=False))
    return df


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker", nargs="?")
    ap.add_argument("--reverify", action="store_true", help="re-check all saved memos and write outputs/summary.csv")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--no-filing", action="store_true")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--reuse", action="store_true", help="reuse outputs/<T>/inputs.json instead of downloading again")
    a = ap.parse_args()
    if a.reverify:
        reverify()
        summary()
        return
    tk = a.ticker.upper()
    out = OUT / tk
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "inputs.json"
    if a.reuse and cache.exists():   # same inputs for the consistency / hallucination runs
        inputs = json.loads(cache.read_text())
        t = pd.read_csv(out / "financials.csv", index_col=0)
        sens = pd.read_csv(out / "sensitivity.csv", index_col=0)
    else:
        inputs, t, sens = build_inputs(tk)
        cache.write_text(json.dumps(inputs, indent=1, default=_js))
        t.to_csv(out / "financials.csv")
        sens.to_csv(out / "sensitivity.csv")
        charts(tk, inputs, t, out)
    v = inputs["VALUATION"]
    print(t.to_string())
    print("DCF per share:", {k: d["value_per_share"] for k, d in v["dcf"].items()}, "price", v["current_price"])
    print("peer stats:", v["peer_stats"])
    if a.no_llm:
        return
    results = []
    for i in range(a.runs):
        payload = {k: val for k, val in inputs.items() if not (a.no_filing and k == "FILING_TEXT")}
        if a.no_filing:
            payload["FILING_TEXT"] = "Not provided"
        md = write_memo(payload)
        tag = ("_nofiling" if a.no_filing else "") + (f"_run{i + 1}" if a.runs > 1 else "")
        (out / f"memo{tag}.md").write_text(md)
        chk = verify(md, payload)
        if a.audit and i == 0:
            chk["audit_10k"] = audit(tk, inputs, md)
        (out / f"checks{tag}.json").write_text(json.dumps(chk, indent=1, default=_js))
        render(tk, md, inputs, t, sens, out, tag)
        results.append(chk)
        print(f"run {i + 1}: view {chk['structure']['draft_view']}, words {chk['structure']['words']}, "
              f"unsupported {chk['unsupported_numbers']}, citations {chk['citation_summary']}, quotes {chk['quotes_found']}")
    if a.runs > 1:
        views = [r["structure"]["draft_view"] for r in results]
        (out / "consistency.json").write_text(json.dumps({"views": views, "stable": len(set(views)) == 1}, indent=1))
        print("draft views:", views)


if __name__ == "__main__":
    main()
