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

## Next steps

1. ~~Transcript source~~ done: `from_structured()` converts rows of the Hugging Face dataset. Extend to many companies.
2. Run the LLM several times per call; compare its fields with the code-computed ones and report the spread.
3. Turn quarter-over-quarter changes into a cross-sectional long/short ranking and backtest it.

```bash
pip install -e .
python projects/06_earnings_call_agent/run.py
ANTHROPIC_API_KEY=... python projects/06_earnings_call_agent/run.py --llm   # needs `pip install anthropic`
```
