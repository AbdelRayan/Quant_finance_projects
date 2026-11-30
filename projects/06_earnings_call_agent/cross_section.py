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


def main(use_llm: bool):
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


def robustness(use: pd.DataFrame):
    """Is the LLM result more than a few companies? Clusters, within-company, leave one out."""
    rows = []
    for x in ["llm_sentiment", "llm_defensiveness"]:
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
    rob.to_csv(OUT / "robustness_llm.csv", index=False)
    g = use.groupby("llm_guidance")[TARGETS].agg(["mean", "count"]).round(3)
    g.to_csv(OUT / "by_guidance.csv")
    print(rob.to_string(index=False))
    print(g.to_string())


def add_llm_fields(calls: pd.DataFrame) -> pd.DataFrame:
    """Claude's judgement fields per call (ANALYST_PROMPT), validated against the schema."""
    df = load_transcripts()
    df["structured_content"] = df["structured_content"].apply(list)
    by_key = {(r["symbol"], pd.Timestamp(r["date"])): r for r in df.to_dict("records")}
    keys = sorted(by_key)
    LABELS.mkdir(parents=True, exist_ok=True)
    for i, row in calls[calls["usable"]].iterrows():
        f = LABELS / f"{row['ticker']}_{row['fiscal']}.json"
        if f.exists():   # one paid call per transcript: answers are kept and reused
            out = json.loads(f.read_text())
        else:
            rec = by_key[(row["ticker"], row["call_time"])]
            prev = [k for k in keys if k[0] == row["ticker"] and k[1] < row["call_time"]]
            prior_text = nlp.to_text(nlp.from_structured(by_key[prev[-1]])) if prev else ""
            out = nlp.call_llm(nlp.to_text(nlp.from_structured(rec)), prior_text)
            f.write_text(json.dumps(out, indent=1))
            print(f"{row['ticker']} {row['fiscal']}: sentiment {out.get('overall_sentiment_score')}")
        problems = nlp.validate_output(out)
        calls.loc[i, "llm_sentiment"] = out.get("overall_sentiment_score")
        calls.loc[i, "llm_defensiveness"] = out.get("q_and_a_defensiveness_score")
        calls.loc[i, "llm_guidance"] = out.get("guidance_direction")
        calls.loc[i, "llm_problems"] = "; ".join(problems)
    return calls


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
    main(ap.parse_args().llm)
