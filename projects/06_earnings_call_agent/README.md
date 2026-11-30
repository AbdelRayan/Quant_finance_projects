# Project 6 (seed): earnings-call analyst agent

Goal: an agent that reads an earnings call transcript and returns a structured JSON of
NLP signals a long/short fund can rank companies by (sentiment, tone, hedge words,
guidance, capex, Q&A defensiveness, cautious quotes, narrative shift vs last quarter).

This first step breaks the analyst prompt into its tasks and works one example end to end.

| File | What it is |
|---|---|
| `sample_transcript.json` | Synthetic Q3 FY2026 call for a fictional company (ARDM). Every sentence has a hand tone label (+ / = / -) and each Q&A answer a response label (direct / partial / deflect). |
| `reference_output.json` | The JSON the prompt should return for that call. |
| `run.py` | Computes the count-type fields with code, writes the reference JSON. `--llm` also sends the prompt to Claude and validates its answer. |
| `page_template.html`, `build_page.py` | The explainer page with one figure per field. |
| `real_call_intel.ipynb` | The code on a real call: Intel Q2 2024 (dividend suspended) vs Q1 2024, from the Hugging Face dataset `kurry/sp500_earnings_transcripts` (MIT, ~33k S&P 500 calls 2005 to May 2025). Hedge counts, hits in context, Intel's hedge rate on every call since 2015, optional Claude run with quote checks. |
| `../../src/qfp/earnings_nlp.py` | The prompt, hedge-word regexes, quote context, tone shares, defensiveness score, LLM call and schema validator. |

## Design rule: code counts, the LLM judges

- **Count / extract** (hedge words, quote context): code, exact and repeatable. Quotes the LLM picks are verified by string search.
- **Classify** (guidance, capex, specificity): LLM, restricted to the allowed values, with the evidence sentence.
- **Score** (sentiment, tone, defensiveness): LLM with a written rubric. Defensiveness = 10 x mean grade, direct 0 / partial 0.5 / deflect 1.
- **Compare** (narrative shift): needs the prior quarter's call, which the prompt does not supply. The agent must fetch it.

## First real-data result (Intel, Q2 2024)

The hedge-word count did **not** flag Intel's dividend-suspension call: 4.6 hedge words per 10k management words vs 6.1 on the prior usable call and an 8.3 average since 2015. The bad news was said plainly, with words that are not hedges. Three data fixes were needed first (Q&A detection, analyst vs management, header turns), plus a quality gate (Q1 2024 is broken in the source) and a negation filter. The judgement fields do flag it (section 4 of the notebook, same figures as the ARDM explainer): sentiment 2.8/10, guidance lowered, capex decelerating, Q&A defensiveness 5.0/10, and a shift from "growth every quarter of 2024" to "protect cash". Judgement labels are in `labels/intel_2024Q2_labels.json` (made by Claude with `earnings_nlp.LABEL_PROMPT`; regenerate with `label_with_claude()`), figures come from `src/qfp/earnings_viz.py`. Details in `real_call_intel.ipynb`.

## At scale: 40 calls vs stock reaction (`cross_section.py`)

**Question.** Do the call's language signals explain how the stock moves afterwards?

**Hypothesis, written before the run.** More hedge words from management ("headwinds",
"uncertainty", "softness" ...) means a warning, so a higher hedge-word rate goes with a lower 5-day
abnormal return and a deeper 5-day drawdown. Primary test: 5-day drawdown on the hedge-word rate.
Reject if the slope is not negative or p > 0.05.

**Data.**
- **Calls:** 10 large companies, one per sector, chosen before looking at returns (AAPL, JPM, XOM,
  JNJ, PG, NKE, BA, INTC, VZ, NEE). Each company's 4 calls held in 2024 gives 40 calls.
- **Prior calls:** the second half of 2023, used for the quarter-on-quarter change.
- **Prices:** Yahoo adjusted closes, with SPY as the benchmark.
- **Quality gate** (same as the Intel notebook): 4 calls fail, because the source's speaker split is
  broken (BA, INTC, JPM and XOM, Q1 2024). That leaves **36 usable calls**.

**Signals (code, no API needed).**
- Hedge words per 10k management words, negation-filtered, safe-harbor text excluded.
- The same rate in the Q&A only.
- The change vs the company's previous usable call.
- Q&A share of management's words.

**Returns.**
- The reaction day is the call date, or the next session if the call is after 16:00.
- From the close before that day, measured against SPY: 1-day return, 5-day cumulative abnormal
  return, and 5-day drawdown (the lowest point of the cumulative abnormal return).

**Statistics.** OLS with robust (HC1) standard errors, and a permutation p-value for R² (10,000
shuffles), because 36 calls is a small sample.

| Target | Signal | Slope p | R² |
|---|---|---|---|
| 1-day return | hedge rate | 0.82 | 0.001 |
| 5-day abnormal return | hedge rate | 0.80 | 0.001 |
| 5-day drawdown | hedge rate | 0.97 | 0.000 |
| 5-day drawdown | change vs previous call | 0.81 | 0.001 |
| 5-day drawdown | all 4 signals together | perm. p 1.00 | 0.001 |

(Full grid of 3 targets x 4 signals: `outputs/cross_section/regressions.csv`; per call: `calls.csv`;
figure: `figures/cross_section/01_hedge_vs_reaction.png`.)

**Verdict: hypothesis rejected.** No signal explains any reaction measure. The best R² in the grid
is 0.007, and no p-value is below 0.37.

Why:
- **The hedge-word rate is mostly company style, not news.** P&G (13-33 per 10k words) and JPMorgan
  (20-29) hedge on every call, whether the stock then rises or falls. Apple, NextEra and Exxon rarely
  hedge.
- **The big moves were said plainly.** These are Intel's August 2024 call (-30% drawdown vs SPY) and
  Nike's June 2024 call (-21%). As in the Intel notebook, the hedge rate on these calls was average.
- **The within-company change doesn't help either** (p = 0.81).

Limits:
- 36 calls and one year. A real effect of R² 0.05 or less could not be detected at this size.
- The source's timestamps are mostly US Eastern, but a few are odd (Nike's June call shows 05:00).
  The 5-day window covers that; the 1-day return for that call does not.

### Claude's reading of the same 36 calls (`cross_section.py --llm`)

**Method.** Claude (claude-sonnet-5-5) got the analyst prompt (`earnings_nlp.ANALYST_PROMPT`), the
full transcript, and the previous call for the narrative-shift field. It returned sentiment (0-10),
Q&A defensiveness (0-10), guidance direction and capex tone. Each answer is saved in
`labels/cross_section/` and checked against the schema; all 36 pass. Same regressions as above.

| Target | Signal | Slope | p (robust) | p (clustered by company) | R² | Permutation p |
|---|---|---|---|---|---|---|
| 5-day drawdown | Claude sentiment | +2.4 pts per sentiment point | 0.035 | 0.036 | **0.25** | **0.003** |
| 5-day drawdown | Claude defensiveness | -2.5 pts per point | 0.020 | 0.067 | 0.18 | 0.009 |
| 5-day abnormal return | Claude sentiment | +2.4 pts | 0.052 | 0.022 | 0.17 | 0.012 |
| 5-day abnormal return | Claude defensiveness | -3.0 pts | 0.010 | 0.044 | 0.18 | 0.009 |
| 1-day return | Claude sentiment | +1.1 pts | 0.31 | 0.29 | 0.06 | 0.16 |
| 5-day drawdown | hedge-word rate (code), for comparison | | 0.97 | | 0.00 | 0.98 |

By guidance (Claude's label): after the 7 "lowered" calls the stock's average 5-day drawdown vs SPY
was -10.7%, vs -2.9% after 22 "reaffirmed" and -0.4% after 5 "raised" calls.

Figure: `figures/cross_section/02_claude_sentiment_vs_drawdown.png`.

**Result.** Reading the call works where counting words did not. Claude's sentiment explains a
quarter of the variation in the 5-day drawdown (R² 0.25). Shuffling the returns 10,000 times gives
an R² that high only 0.3% of the time. Lower sentiment and more defensive answers go with worse
5-day moves. The 1-day return is not explained.

**How far to trust it** (`outputs/cross_section/robustness_llm.csv`):
- **Not one outlier.** Dropping any one company leaves R² between 0.18 and 0.35, with the same sign every time.
- **But mostly between companies, not within them.** Comparing each company's calls only with its
  own average, sentiment explains 7% of the drawdown (p = 0.12, not significant). The result is
  largely "Nike, Intel and Boeing sounded worse all year and fell", not "a company's call that
  sounded worse than usual fell more".
- **Multiple tests.** 6 Claude tests were run. The drawdown result passes a Bonferroni correction on
  its permutation p (0.003 < 0.05/6), but not on the robust t-test p (0.035).
- **Hindsight.** Claude's training data covers 2024, so it may know how these stocks moved. Tested
  below with anonymised transcripts.
- **Small sample.** 36 calls, 10 companies, one year.

### Hindsight check: the same 36 calls, anonymised (`cross_section.py --llm --blind`)

**What is removed** (`earnings_nlp.anonymise`, lists in `cross_section.BLIND_TERMS`):
- company names, short forms and tickers;
- every speaker's name, replaced by [EXECUTIVE n] or [ANALYST n];
- about 50 analyst firms, websites, years, months and quarter labels;
- give-away products and events (iPhone, 737 MAX, the Alaska Airlines door plug, Pioneer, Stelara ...).

Claude is told the call is anonymised and not to guess the company or the date. The prior call it
gets for comparison is anonymised the same way. Answers go to `labels/cross_section_blind/`; the
named answers are kept.

**Leak check** (`outputs/cross_section/blind_leak_check.csv`, excerpts in `blind_excerpts.txt`):
- No speaker names or 4-digit years remain in any of the 40 calls.
- One company word remains: a lowercase "chase" in one JPMorgan call.
- Context cannot be removed. An aircraft maker talking to the FAA, or a chip maker's "client CPU", still
  shows the industry, and a careful reader could often guess the company. The blind run removes
  recall by name, not every clue.

| Test | Named R² | Named perm. p | Anonymised R² | Anonymised perm. p | Anonymised p (clustered) |
|---|---|---|---|---|---|
| Sentiment vs 5-day drawdown | 0.25 | 0.003 | **0.24** | **0.003** | 0.048 |
| Sentiment vs 5-day abnormal return | 0.17 | 0.012 | 0.14 | 0.026 | 0.026 |
| Defensiveness vs 5-day abnormal return | 0.18 | 0.009 | 0.15 | 0.018 | 0.093 |
| Defensiveness vs 5-day drawdown | 0.18 | 0.009 | 0.11 | 0.048 | 0.145 |
| Sentiment vs 1-day return | 0.06 | 0.16 | 0.07 | 0.12 | 0.28 |

**How the two readings compare:**
- **Scores barely change.** Sentiment correlates 0.975 between the named and anonymised readings,
  with a mean absolute difference of 0.22 points; defensiveness correlates 0.84. Guidance direction is
  the same on 33 of 36 calls.
- **Guidance, anonymised.** After the 6 calls labelled "lowered", the average 5-day drawdown was
  -13.6%, vs -2.5% after "reaffirmed" and -0.4% after "raised".
- **Robustness, anonymised.** Dropping any one company leaves R² between 0.17 and 0.34, with the same
  sign each time. Within companies the effect is still weak (R² 0.04, p = 0.27).

**Verdict.** The sentiment result survives anonymisation almost unchanged (R² 0.25 to 0.24,
permutation p 0.003 in both), so it does not come from Claude recognising the company by name. The
defensiveness result weakens. The two limits from before still hold: the effect is mostly between
companies, and 36 calls is a small sample.

Figure: `figures/cross_section/03_named_vs_blind.png`. Left: named vs anonymised score for each call.
Middle and right: the same regression on each reading.

## Next steps

1. ~~Transcript source~~ done: `from_structured()` converts rows of the Hugging Face dataset. Extend to many companies.
2. Run the LLM several times per call; compare its fields with the code-computed ones and report the spread.
3. Turn quarter-over-quarter changes into a cross-sectional long/short ranking and backtest it.
4. Widen to more companies and years so the within-company effect can be tested (the anonymised re-run is done).

```bash
pip install -e .
python projects/06_earnings_call_agent/run.py
ANTHROPIC_API_KEY=... python projects/06_earnings_call_agent/run.py --llm   # needs `pip install anthropic`
```
