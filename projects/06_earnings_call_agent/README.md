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
| `../../src/qfp/earnings_nlp.py` | The prompt, hedge-word regexes, quote context, tone shares, defensiveness score, LLM call and schema validator. |

## Design rule: code counts, the LLM judges

- **Count / extract** (hedge words, quote context): code, exact and repeatable. Quotes the LLM picks are verified by string search.
- **Classify** (guidance, capex, specificity): LLM, restricted to the allowed values, with the evidence sentence.
- **Score** (sentiment, tone, defensiveness): LLM with a written rubric. Defensiveness = 10 x mean grade, direct 0 / partial 0.5 / deflect 1.
- **Compare** (narrative shift): needs the prior quarter's call, which the prompt does not supply. The agent must fetch it.

## Next steps

1. Transcript fetcher tool (current + prior quarter) for a few real companies.
2. Run the LLM several times per call; compare its fields with the code-computed ones and report the spread.
3. Turn quarter-over-quarter changes into a cross-sectional long/short ranking and backtest it.

```bash
pip install -e .
python projects/06_earnings_call_agent/run.py
ANTHROPIC_API_KEY=... python projects/06_earnings_call_agent/run.py --llm   # needs `pip install anthropic`
```
