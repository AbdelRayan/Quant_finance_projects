# Project 8: forensic accounting fraud detector

Goal: spot companies that make their numbers look better than they are, the way Big 4 forensic
teams and short sellers do. Load five years of statements, compute the classic manipulation and
distress scores, then let an LLM read management's own words (MD&A, earnings calls) and flag
where the story contradicts the numbers. Test: would it have caught **Wirecard**?

Explainer with every figure and "how to read it" notes: https://claude.ai/artifact/Uc3PXxFwMaAwZb9gJZunom

## Design rule: code does the maths, the LLM reads the words

| Step | Who | Where |
|---|---|---|
| Beneish M-Score + 8 parts, Altman Z / Z' / Z'', accruals, DSO/DIO/DPO, margins, cash conversion | Code | `src/qfp/forensic.py` (`ratios`, `panel`) |
| 8 numbers-only red-flag rules and a 1-10 numbers-only score | Code | `forensic.red_flags`, `quant_risk_score` |
| Restatement history (values a later 10-K changed) | Code | `src/qfp/sec_data.py` (`restatements`) |
| Statements and MD&A text for US firms | Code | `sec_data.annual_line_items` (as first reported), `mdna_text` (10-K Item 7) |
| Find narrative-vs-numbers gaps, pattern, severity, diligence step, composite score, short/pass note | LLM | `src/qfp/forensic_llm.py` (`FULL_PROMPT` = the prompt as received, plus an output contract) |
| Check the LLM: quote exists word for word (and < 15 words), numbers exist in the panel for the metric named, pattern in the 10 labels, scores 1-10 | Code | `forensic_llm.verify` |
| Figures, one per output | Code | `src/qfp/forensic_viz.py` |

## Run

```bash
pip install -e ".[forensic]"
python run.py                     # demo: 15 fictional companies, reference answers, all figures
python run.py --llm               # Claude writes the gap analysis (ANTHROPIC_API_KEY)
SEC_USER_AGENT="Your Name your@email" python run.py --sec [--llm]   # 18 real US companies (companies.json)
python wirecard.py --key-figures  # Wirecard step 1 (works anywhere)
python wirecard.py --download     # step 2: annual reports 2014-2018 -> text + management reports
python wirecard.py [--llm]        # step 3: needs data/wirecard_line_items.csv filled from the PDFs
```

SEC EDGAR and wirecard.com are blocked from the cloud container; the `--sec` and Wirecard steps
2-3 run on your own machine.

## Demo results (fictional companies, `make_demo_data.py`)

| Company | Planted | M-Score 2018 | Cash conversion 2018 | Rules fired 2018 | Composite | Call |
|---|---|---|---|---|---|---|
| Halvard Pay (HVP) | Wirecard-like: receivables balloon, profit not cash | -1.71 | 0.38 | 4 | 8.5 | short |
| Brightline Apparel (BRTA) | channel stuffing 2017-18 | -1.56 | 0.30 | 7 | 7.5 | short |
| Northgate Foods (NGF) | clean control | -2.55 | 1.35 | 0 | 1.5 | pass |

The other 12 fictional peers stay below -1.78 every year. HVP only just crosses the M-Score line
(-1.78 in 2016, -1.71 in 2018) even though its cash conversion halves: a slow fraud barely moves
Beneish, which is the case for the narrative layer. Altman Z'' rates HVP "safe" throughout:
it measures distress, not fraud. The gap answers in `reference/` are hand-written references, not
a model run; `verify` confirms all 8 quotes and every number.

## Wirecard

Point in time: only the 2014-2018 annual reports (the 2019 report was never signed off).
Step 1 uses the key figures printed on page 1 of each report (`data/wirecard_key_figures.csv`,
source per row). On those alone Wirecard looks healthy: revenue 601 -> 2,016 EUR m, "adjusted"
operating cash flow about 0.83-0.92 of EBITDA. The adjustment is Wirecard's own definition, so the
full test uses the unadjusted cash-flow statement and balance sheet (steps 2-3).

## Real companies (`companies.json`)

7 cases (Under Armour, MiMedx, Kraft Heinz, GE, Super Micro, Valeant, Synchronoss) + Wirecard,
each on the 5 fiscal years before the problem became public, and 11 industry peers.
