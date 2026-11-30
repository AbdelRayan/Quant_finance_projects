"""Project 6 at scale: 40 earnings calls (10 tickers x the 4 calls held in 2024).

Question: do the call's language signals explain the stock's reaction in the next 5 sessions?

Hypothesis (written before the run): management that hedges more ("headwinds", "uncertainty",
"softness" ...) is warning about something, so a higher hedge-word rate goes with a lower
5-day abnormal return and a deeper 5-day drawdown. Primary test: drawdown_5d on hedge_rate.
Reject if the slope is not negative or its p-value is above 0.05.

    pip install -e ".[agent]"
    python cross_section.py            # code signals only (no API key needed)
    python cross_section.py --llm      # also Claude's judgement fields per call (ANTHROPIC_API_KEY)

Data: transcripts from the Hugging Face dataset kurry/sp500_earnings_transcripts (MIT), prices
from Yahoo Finance (adjusted closes), SPY as the benchmark.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from qfp import earnings_nlp as nlp, earnings_study as es  # noqa: E402
from qfp.data import fetch_prices  # noqa: E402

# One large company per sector, chosen before looking at any returns.
TICKERS = ["AAPL", "JPM", "XOM", "JNJ", "PG", "NKE", "BA", "INTC", "VZ", "NEE"]
BENCH = "SPY"
YEAR = 2024
SOURCE = os.environ.get("TRANSCRIPTS_PARQUET",
                        "hf://datasets/kurry/sp500_earnings_transcripts/parquet_files/part-0.parquet")
CACHE = HERE / "data_cross_section_transcripts.parquet"     # gitignored (data_*.parquet)
OUT, FIGS = HERE / "outputs" / "cross_section", HERE / "figures" / "cross_section"
LABELS = HERE / "labels" / "cross_section"   # Claude's answer per call (cached)
LABELS_BLIND = HERE / "labels" / "cross_section_blind"   # same, on anonymised transcripts (--blind)
C, P, X = "[COMPANY]", "[PRODUCT]", "[EVENT]"
# Company names, short forms, tickers, other group companies and give-away products / events (best effort).
BLIND_TERMS = {
    "AAPL": {**dict.fromkeys(["Apple Inc.", "Apple", "AAPL"], C),
             **dict.fromkeys(["iPhone", "iPad", "MacBook", "Mac", "AirPods", "Apple Watch", "Vision Pro", "App Store",
                              "iCloud", "Siri", "iOS", "macOS", "Apple Pay", "Apple TV", "Apple Music", "Apple Intelligence"], P),
             **dict.fromkeys(["Worldwide Developers Conference", "WWDC"], X)},
    "BA": {**dict.fromkeys(["The Boeing Company", "Boeing", "BA"], C),
           **dict.fromkeys(["737 MAX", "737-9", "737-7", "737-10", "737", "787", "777X", "777", "767", "MAX", "Starliner",
                            "KC-46", "T-7", "MQ-25", "Spirit AeroSystems", "BCA", "BDS", "BGS"], P),
           **dict.fromkeys(["Alaska Airlines", "Alaska", "door plug", "1282"], X)},
    "INTC": {**dict.fromkeys(["Intel Corporation", "Intel", "INTC"], C),
             **dict.fromkeys(["Gaudi 3", "Gaudi", "Xeon", "Core Ultra", "Meteor Lake", "Lunar Lake", "Arrow Lake",
                              "Panther Lake", "Clearwater Forest", "Sierra Forest", "Granite Rapids", "Falcon Shores",
                              "18A", "20A", "Intel 3", "Intel 4", "Mobileye", "Altera", "IFS"], P)},
    "JNJ": {**dict.fromkeys(["Johnson & Johnson", "Johnson and Johnson", "J&J", "JNJ"], C),
            **dict.fromkeys(["Stelara", "Darzalex", "Carvykti", "Tremfya", "Rybrevant", "Lazcluze", "Spravato",
                             "Erleada", "Xarelto", "Imbruvica", "Shockwave", "Abiomed", "Impella", "Kenvue",
                             "Ambrx", "Proteologix", "Intra-Cellular", "Caplyta", "talc"], P)},
    "JPM": {**dict.fromkeys(["JPMorgan Chase", "JPMorgan", "J.P. Morgan", "Chase", "JPM"], C),
            **dict.fromkeys(["First Republic", "Visa B", "Visa"], X)},
    "NEE": {**dict.fromkeys(["NextEra Energy Resources", "NextEra Energy Partners", "NextEra Energy", "NextEra",
                             "Florida Power & Light", "Florida Power and Light", "FPL", "Gulf Power", "NEER", "NEP",
                             "NEE"], C),
            **dict.fromkeys(["Florida"], "[REGION]")},
    "NKE": {**dict.fromkeys(["NIKE, Inc.", "Nike", "NKE"], C),
            **dict.fromkeys(["Jordan Brand", "Jordan", "Converse", "Air Force 1", "Air Max", "Pegasus", "Dunk", "Swoosh",
                             "Vomero", "Pegasus Premium", "Nike Direct", "SNKRS"], P)},
    "PG": {**dict.fromkeys(["The Procter & Gamble Company", "Procter & Gamble", "Procter and Gamble", "P&G", "PG"], C),
           **dict.fromkeys(["Tide", "Pampers", "Gillette", "Olay", "Charmin", "Bounty", "SK-II", "Pantene",
                            "Head & Shoulders", "Crest", "Oral-B", "Febreze", "Downy", "Ariel", "Vicks", "Luvs",
                            "Swiffer"], P)},
    "VZ": {**dict.fromkeys(["Verizon Communications", "Verizon Business", "Verizon Consumer", "Verizon", "VZ"], C),
           **dict.fromkeys(["Fios", "myPlan", "myHome", "Total Wireless", "Tracfone", "Frontier"], P)},
    "XOM": {**dict.fromkeys(["Exxon Mobil Corporation", "ExxonMobil", "Exxon Mobil", "Exxon", "Mobil", "XOM",
                             "Imperial Oil", "Esso"], C),
            **dict.fromkeys(["Pioneer Natural Resources", "Pioneer", "Denbury", "Golden Pass", "Baytown"], X),
            **dict.fromkeys(["Guyana", "Stabroek", "Yellowtail", "Payara"], "[REGION]")},
}
SIGNALS = ["hedge_rate", "hedge_rate_qa", "hedge_change", "qa_share"]
TARGETS = ["ret_1d", "car_5d", "drawdown_5d"]


def load_transcripts() -> pd.DataFrame:
    import duckdb
    if not CACHE.exists():
        con = duckdb.connect()
        if SOURCE.startswith(("hf://", "http")):
            con.sql("INSTALL httpfs; LOAD httpfs;")
        tick = ", ".join(f"'{t}'" for t in TICKERS)
        con.sql(f"""COPY (SELECT symbol, company_name, year, quarter, date, content, structured_content
                    FROM '{SOURCE}' WHERE symbol IN ({tick})
                    AND date >= '{YEAR - 1}-07-01' AND date < '{YEAR + 1}-01-01')
                    TO '{CACHE}' (FORMAT parquet)""")
    return duckdb.sql(f"SELECT * FROM '{CACHE}' ORDER BY symbol, date").df()


def mgmt_words(tr: dict, section: str | None = None) -> int:
    return sum(len(t.split()) for g, _, t in nlp.sentences(tr, skip_safe_harbor=True)
               if g["role"] == "Management" and (section is None or g["section"] == section))


def hedges(tr: dict, section: str | None = None) -> int:
    if section is None:
        return sum(nlp.hedge_word_counts(tr, skip_safe_harbor=True, management_only=True, skip_negated=True).values())
    part = {**tr, "segments": [g for g in tr["segments"] if g["section"] == section]}
    return sum(nlp.hedge_word_counts(part, skip_safe_harbor=True, management_only=True, skip_negated=True).values())


def features(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for rec in df.to_dict("records"):
        rec["structured_content"] = list(rec["structured_content"])
        tr = nlp.from_structured(rec)
        w, wq = mgmt_words(tr), mgmt_words(tr, "qa")
        rows.append({"ticker": rec["symbol"], "fiscal": f"{rec['year']}Q{rec['quarter']}",
                     "call_time": pd.Timestamp(rec["date"]), "coverage": round(nlp.coverage(rec), 3),
                     "mgmt_words": w, "hedges": hedges(tr),
                     "hedge_rate": 1e4 * hedges(tr) / max(w, 1),
                     "hedge_rate_qa": 1e4 * hedges(tr, "qa") / max(wq, 1) if wq else None,
                     "qa_share": wq / max(w, 1)})
    f = pd.DataFrame(rows).sort_values(["ticker", "call_time"])
    # Same quality gate as the Intel notebook: the speaker split keeps >= 80% of the text and
    # management says >= 2,000 words.
    f["usable"] = (f["coverage"] >= 0.8) & (f["mgmt_words"] >= 2000)
    ok = f[f["usable"]]   # change vs the previous call that passed the gate (a broken call is not a baseline)
    f["hedge_change"] = ok.groupby("ticker")["hedge_rate"].diff()
    return f


def main(use_llm: bool, blind: bool = False):
    OUT.mkdir(parents=True, exist_ok=True)
    f = features(load_transcripts())
    calls = f[f["call_time"].dt.year == YEAR].copy()
    prices = fetch_prices(TICKERS + [BENCH], start=f"{YEAR - 1}-12-01", end=f"{YEAR + 1}-01-31")
    for i, row in calls.iterrows():
        d0 = es.reaction_day(row["call_time"], prices.index)
        calls.loc[i, "reaction_day"] = d0
        for k, v in es.event_returns(prices, row["ticker"], BENCH, d0).items():
            calls.loc[i, k] = v
    if use_llm:
        calls = add_llm_fields(calls)
    if blind:
        calls = compare_blind(calls)
    calls.to_csv(OUT / "calls.csv", index=False)
    print(f"{len(calls)} calls in {YEAR}, {int(calls['usable'].sum())} pass the quality gate")
    use = calls[calls["usable"]]

    res = []
    for y in TARGETS:
        for x in SIGNALS + (["llm_sentiment", "llm_defensiveness"] if use_llm else []):
            r = es.ols(use[y], use[[x]])
            res.append({"target": y, "signal": x, "n": r["n"], "slope": r["coef"][x], "t": r["t"][x],
                        "p": r["p"][x], "r2": round(r["r2"], 3), "perm_p_r2": r["perm_p_r2"]})
    res = pd.DataFrame(res)
    res.to_csv(OUT / "regressions.csv", index=False)
    multi = {y: es.ols(use[y], use[SIGNALS]) for y in TARGETS}
    (OUT / "multivariate.json").write_text(json.dumps(multi, indent=1, default=str))
    print(res.to_string(index=False))
    for y, r in multi.items():
        print(f"{y} on all {len(SIGNALS)} signals: R2 {r['r2']:.3f}, adj {r['adj_r2']:.3f}, perm p {r['perm_p_r2']:.3f}")
    figures(use, res)
    if use_llm:
        robustness(use)
        figure_llm(use)


def figure_llm(use: pd.DataFrame):
    """Claude's sentiment vs the 5-day drawdown, next to the hedge-word rate on the same calls."""
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
    for ax, x, lab, col in [(axes[0], "hedge_rate", "Hedge words per 10k management words (code)", "#9aa3b0"),
                            (axes[1], "llm_sentiment", "Claude sentiment score, 0-10", "#2a78d6")]:
        r = es.ols(use["drawdown_5d"], use[[x]])
        ax.scatter(use[x], 100 * use["drawdown_5d"], s=40, color=col, edgecolor="white", lw=.8)
        for _, c in use.iterrows():
            ax.annotate(c["ticker"], (c[x], 100 * c["drawdown_5d"]), fontsize=6.5, color="#6b6b6b",
                        xytext=(3, 2), textcoords="offset points")
        xs = pd.Series(sorted(use[x]))
        ax.plot(xs, 100 * (r["coef"]["const"] + r["coef"][x] * xs), color="#e34d4d", lw=1.6)
        ax.set_xlabel(lab)
        ax.set_title(f"R² {r['r2']:.2f}, permutation p {r['perm_p_r2']:.3f}", loc="left", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Worst point in 5 days after the call, vs SPY (%)")
    fig.suptitle(f"Counting words vs reading the call: {len(use)} earnings calls in {YEAR}",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGS / "02_claude_sentiment_vs_drawdown.png", dpi=150)


def robustness(use: pd.DataFrame, pre: str = "llm") -> pd.DataFrame:
    """Is the LLM result more than a few companies? Clusters, within-company, leave one out."""
    rows = []
    for x in [f"{pre}_sentiment", f"{pre}_defensiveness"]:
        for y in TARGETS:
            cl = es.ols(use[y], use[[x]], groups=use["ticker"], n_perm=1)
            dm = lambda c: use[c] - use.groupby("ticker")[c].transform("mean")   # within-company
            wi = es.ols(dm(y), dm(x).to_frame(x))
            loo = [es.ols(use.loc[use.ticker != t, y], use.loc[use.ticker != t, [x]], n_perm=1)
                   for t in sorted(use.ticker.unique())]
            rows.append({"signal": x, "target": y, "r2": round(cl["r2"], 3), "p_cluster": cl["p"][x],
                         "within_slope": wi["coef"][x], "within_r2": round(wi["r2"], 3),
                         "within_perm_p": wi["perm_p_r2"],
                         "loo_r2_min": round(min(r["r2"] for r in loo), 3),
                         "loo_r2_max": round(max(r["r2"] for r in loo), 3),
                         "loo_same_sign": sum(np.sign(r["coef"][x]) == np.sign(cl["coef"][x]) for r in loo)})
    rob = pd.DataFrame(rows)
    sfx = "" if pre == "llm" else f"_{pre}"
    rob.to_csv(OUT / f"robustness_llm{sfx}.csv", index=False)
    g = use.groupby(f"{pre}_guidance")[TARGETS].agg(["mean", "count"]).round(3)
    g.to_csv(OUT / f"by_guidance{sfx}.csv")
    print(rob.to_string(index=False))
    print(g.to_string())
    return rob


def compare_blind(calls: pd.DataFrame) -> pd.DataFrame:
    """Score the anonymised calls and compare them with the named run (hindsight check)."""
    leaks = leak_check()
    calls = add_llm_fields(calls, blind=True)
    calls.to_csv(OUT / "calls.csv", index=False)
    use = calls[calls["usable"]]
    rows = []
    for field in ["sentiment", "defensiveness"]:
        for y in TARGETS:
            for pre, name in [("llm", "named"), ("blind", "blinded")]:
                r = es.ols(use[y], use[[f"{pre}_{field}"]])
                rc = es.ols(use[y], use[[f"{pre}_{field}"]], groups=use["ticker"], n_perm=1)
                rows.append({"field": field, "target": y, "run": name, "slope": r["coef"][f"{pre}_{field}"],
                             "r2": round(r["r2"], 3), "p_robust": r["p"][f"{pre}_{field}"],
                             "p_cluster": rc["p"][f"{pre}_{field}"], "perm_p_r2": r["perm_p_r2"]})
    cmp_ = pd.DataFrame(rows)
    cmp_.to_csv(OUT / "named_vs_blind.csv", index=False)
    agree = {f: round(float(use[f"llm_{f}"].corr(use[f"blind_{f}"])), 3) for f in ["sentiment", "defensiveness"]}
    agree["guidance_same"] = int((use["llm_guidance"] == use["blind_guidance"]).sum())
    agree["n"] = len(use)
    agree["mean_abs_sentiment_diff"] = round(float((use["llm_sentiment"] - use["blind_sentiment"]).abs().mean()), 2)
    agree["leaks"] = {"calls_with_company_name_left": int((leaks["company_left"] != "").sum()),
                      "calls_with_person_names_left": int((leaks["names_left"] != "").sum()),
                      "calls_with_years_left": int((leaks["years_left"] > 0).sum())}
    (OUT / "named_vs_blind_agreement.json").write_text(json.dumps(agree, indent=1))
    print(cmp_.to_string(index=False))
    print(agree)
    robustness(use, "blind")
    figure_named_vs_blind(use, cmp_)
    return calls


def figure_named_vs_blind(use: pd.DataFrame, cmp_: pd.DataFrame):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))
    a = axes[0]
    a.scatter(use["llm_sentiment"], use["blind_sentiment"], s=40, color="#7a5bd6", edgecolor="white", lw=.8)
    for _, c in use.iterrows():
        a.annotate(c["ticker"], (c["llm_sentiment"], c["blind_sentiment"]), fontsize=6.5, color="#6b6b6b",
                   xytext=(3, 2), textcoords="offset points")
    lo, hi = 2, 8
    a.plot([lo, hi], [lo, hi], color="#bbbbbb", lw=1, ls="--")
    a.set_xlim(lo, hi), a.set_ylim(lo, hi)
    a.set_xlabel("Sentiment, named transcript"), a.set_ylabel("Sentiment, anonymised transcript")
    a.set_title(f"Same calls, two readings (correlation {use['llm_sentiment'].corr(use['blind_sentiment']):.2f})",
                loc="left", fontsize=10)
    for a, pre, lab, col in [(axes[1], "llm", "named", "#2a78d6"), (axes[2], "blind", "anonymised", "#7a5bd6")]:
        x = f"{pre}_sentiment"
        r = cmp_[(cmp_.field == "sentiment") & (cmp_.target == "drawdown_5d") & (cmp_.run == ("named" if pre == "llm" else "blinded"))].iloc[0]
        a.scatter(use[x], 100 * use["drawdown_5d"], s=40, color=col, edgecolor="white", lw=.8)
        b = es.ols(use["drawdown_5d"], use[[x]], n_perm=1)["coef"]
        xs = pd.Series(sorted(use[x]))
        a.plot(xs, 100 * (b["const"] + b[x] * xs), color="#e34d4d", lw=1.6)
        a.set_xlabel(f"Claude sentiment, {lab} transcript (0-10)")
        a.set_ylabel("Worst point in 5 days vs SPY (%)")
        a.set_title(f"{lab}: R² {r['r2']:.2f}, permutation p {r['perm_p_r2']:.3f}", loc="left", fontsize=10)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Does Claude need to know the company? Named vs anonymised transcripts, 36 calls in 2024",
                 x=0.01, ha="left", fontweight="bold")
    fig.text(0.01, 0.015, "How to read: left, dots on the dashed line = the same score with and without names.\n"
             "Middle and right: the same test (sentiment vs the 5-day drawdown) on each reading; if the right panel "
             "keeps the slope, the result does not depend on knowing who the company is.",
             fontsize=8.5, color="#555555")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(FIGS / "03_named_vs_blind.png", dpi=150)


def call_text(rec: dict, blind: bool) -> str:
    tr = nlp.from_structured(rec)
    return nlp.to_blind_text(tr, BLIND_TERMS[rec["symbol"]]) if blind else nlp.to_text(tr)


def add_llm_fields(calls: pd.DataFrame, blind: bool = False) -> pd.DataFrame:
    """Claude's judgement fields per call (ANALYST_PROMPT), validated against the schema.

    ``blind``: send anonymised transcripts (``nlp.to_blind_text``) and keep the answers apart."""
    labels = LABELS_BLIND if blind else LABELS
    df = load_transcripts()
    df["structured_content"] = df["structured_content"].apply(list)
    by_key = {(r["symbol"], pd.Timestamp(r["date"])): r for r in df.to_dict("records")}
    keys = sorted(by_key)
    labels.mkdir(parents=True, exist_ok=True)
    for i, row in calls[calls["usable"]].iterrows():
        f = labels / f"{row['ticker']}_{row['fiscal']}.json"
        if f.exists():   # one paid call per transcript: answers are kept and reused
            out = json.loads(f.read_text())
        else:
            rec = by_key[(row["ticker"], row["call_time"])]
            prev = [k for k in keys if k[0] == row["ticker"] and k[1] < row["call_time"]]
            prior_text = call_text(by_key[prev[-1]], blind) if prev else ""
            out = nlp.call_llm(call_text(rec, blind), prior_text)
            f.write_text(json.dumps(out, indent=1))
            print(f"{row['ticker']} {row['fiscal']}: sentiment {out.get('overall_sentiment_score')}")
        problems = nlp.validate_output(out)
        pre = "blind" if blind else "llm"
        calls.loc[i, f"{pre}_sentiment"] = out.get("overall_sentiment_score")
        calls.loc[i, f"{pre}_defensiveness"] = out.get("q_and_a_defensiveness_score")
        calls.loc[i, f"{pre}_guidance"] = out.get("guidance_direction")
        calls.loc[i, f"{pre}_problems"] = "; ".join(problems)
    return calls


def leak_check(sample: int = 3) -> pd.DataFrame:
    """Count what survives anonymisation in each blinded call: company names and tickers, speaker
    names, analyst firms and 4-digit years. Writes 3 excerpts to look at by eye."""
    df = load_transcripts()
    df["structured_content"] = df["structured_content"].apply(list)
    rows, excerpts = [], []
    for rec in df.to_dict("records"):
        if pd.Timestamp(rec["date"]).year != YEAR:
            continue
        text = call_text(rec, blind=True)
        names = {p for t in rec["structured_content"] for p in re.split(r"[\s.]+", t.get("speaker") or "")
                 if len(p) > 2 and p[0].isupper() and p != "Operator"}
        comp = [k for k, v in BLIND_TERMS[rec["symbol"]].items() if v == C]
        hit = lambda words, flags=0: sorted({w for w in words if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text, flags)})
        rows.append({"ticker": rec["symbol"], "date": str(rec["date"])[:10],
                     "company_left": "; ".join(hit(comp, re.I)), "names_left": "; ".join(hit(names)),
                     "firms_left": "; ".join(hit(nlp.ANALYST_FIRMS)),
                     "years_left": len(re.findall(r"\b(?:19|20)\d{2}\b", text))})
        if len(excerpts) < sample and rec["symbol"] in ("AAPL", "BA", "NKE"):
            body = text.split("\n", 3)[-1]
            excerpts.append(f"--- {rec['symbol']} {str(rec['date'])[:10]}\n{body[2000:3500]}")
    out = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / "blind_leak_check.csv", index=False)
    (OUT / "blind_excerpts.txt").write_text("\n\n".join(excerpts))
    return out


def figures(use: pd.DataFrame, res: pd.DataFrame):
    import matplotlib.pyplot as plt
    FIGS.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    for ax, y in zip(axes, TARGETS):
        r = res[(res.target == y) & (res.signal == "hedge_rate")].iloc[0]
        ax.scatter(use["hedge_rate"], 100 * use[y], s=36, color="#2a78d6", edgecolor="white", lw=.8)
        for _, c in use.iterrows():
            ax.annotate(c["ticker"], (c["hedge_rate"], 100 * c[y]), fontsize=6.5, color="#6b6b6b",
                        xytext=(3, 2), textcoords="offset points")
        b = es.ols(use[y], use[["hedge_rate"]])["coef"]
        xs = pd.Series(sorted(use["hedge_rate"]))
        ax.plot(xs, 100 * (b["const"] + b["hedge_rate"] * xs), color="#e34d4d", lw=1.6)
        ax.axhline(0, color="#bbbbbb", lw=.8)
        ax.set_xlabel("Hedge words per 10k management words")
        ax.set_ylabel(f"{y} vs SPY (%)")
        ax.set_title(f"{y}: R² {r['r2']:.2f}, slope p {r['p']:.2f}", loc="left", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(f"Hedge-word rate vs stock reaction, {len(use)} earnings calls in {YEAR} (10 tickers)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGS / "01_hedge_vs_reaction.png", dpi=150)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--blind", action="store_true",
                    help="with --llm: also score anonymised transcripts and compare named vs blinded")
    a = ap.parse_args()
    main(a.llm or a.blind, a.blind)
