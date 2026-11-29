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

## Wirecard result

**Short answer: the numbers-only tools would not have caught Wirecard. The narrative check finds
the right questions, but only after the numbers are put on one definition by hand, and it was not
done blind.**

### Data (`data/wirecard_line_items.csv`, EUR m)

2013-2018 from the consolidated statements of the 2014-2018 annual reports; every cell has a row in
`data/wirecard_line_items_sources.csv` (report, PDF page, label and value as printed); 159 rows,
each value found on the page it cites. Each year comes from its own report (2013 from the 2014
report's prior-year column), so a window ending in 2016 is what an analyst had in April 2017.
Restated values from later reports are recorded in the sources file but not used.

Choices, stated once:
- sga = personnel expenses + other operating expenses (2018 also "impairment losses of financial
  assets", a new IFRS 9 line that used to sit in other operating expenses).
- depreciation = all amortisation and depreciation (incl. M&A-related).
- cfo = the unadjusted "cash flow from operating activities". Wirecard's "adjusted" figure is in
  the sources file as `cfo_adjusted`.
- receivables: the 2014 report prints one "trade and other receivables" line (354.6); from 2015
  Wirecard splits out "receivables of the acquiring business". The main panel adds the two back
  together every year so the series has one definition. Payables likewise.
- securities = non-current "financial and other assets / interest-bearing securities" + equity-method
  investments. long_term_debt = non-current interest-bearing liabilities. market_cap empty (Z'').

Extraction fix: the 2018 PDF's text layer has no digits (the font maps them to nothing), so
`wirecard.py` now reads 2018 with PyMuPDF and maps the ten digit glyphs back (`GLYPH_DIGITS`);
checked against the rendered statement pages. The management-report cut now runs from the first
page headed "management report" to the page before the balance sheet (it used to pick text from the
notes for 2015-2017).

### Numbers only

As printed (the brief's definition):

| Year | DSO (days) | Cash conversion | Accruals / assets | M-Score | Altman Z'' | Rules fired |
|---|---|---|---|---|---|---|
| 2014 | 215 | 1.20 | -0.012 | -2.24 | 3.75 | none |
| 2015 | 212 | 1.25 | -0.015 | -2.37 | 2.93 | none |
| 2016 | 210 | 1.10 | -0.009 | -2.32 | 3.43 | none |
| 2017 | 174 | 2.17 | -0.076 | -2.59 | 2.95 | dio_jump |
| 2018 | 189 | 2.16 | -0.077 | -2.48 | 3.56 | receivables_outgrow_sales |

Like-for-like (`wirecard.like_for_like`): trade and other receivables only, trade payables only, and
operating cash flow *before* banking operations. From 2016 the printed cash flow includes the change
in customer deposits of Wirecard Bank, which is not cash earned.

| Year | DSO (days) | Cash conversion | Accruals / assets | M-Score | Altman Z'' | Rules fired |
|---|---|---|---|---|---|---|
| 2014 | 43 | 1.20 | -0.012 | n/a (no 2013 split) | 3.75 | none |
| 2015 | 54 | 1.25 | -0.015 | -2.13 | 2.93 | dso_jump, receivables_outgrow_sales |
| 2016 | 68 | 1.00 | 0.000 | -2.03 | 3.43 | dso_jump, receivables_outgrow_sales |
| 2017 | 66 | 1.34 | -0.022 | -2.23 | 2.95 | dio_jump |
| 2018 | 65 | 1.34 | -0.023 | -2.35 | 3.56 | none |

- **M-Score never crosses -1.78** in any year on either definition. Its largest part is sales growth
  (SGI, +0.22 to +0.40); accruals (TATA) pull it *down*, because printed cash flow beats profit.
- **Altman Z'' is "safe" every year.** It measures distress, and Wirecard looked well funded.
- **Cash conversion never drops below 0.8.** The fake profits were matched by reported cash (the
  EUR 1.9bn in trustee accounts), so a cash-vs-profit test cannot see them.
- Rules: as printed, only an immaterial inventory jump (2017) and receivables outgrowing sales in
  2018. Like-for-like, the receivables rules fire in 2015 and 2016: trade receivables grew 60% and
  68% while revenue grew 28% and 33%.

Point in time (`outputs/wirecard/point_in_time.csv`), numbers-only score for the last year of each window:

| Reports up to | As printed | Like-for-like |
|---|---|---|
| 2016 (April 2017) | 1.0 | 5.5 (two receivables rules) |
| 2017 (April 2018) | 3.2 (dio_jump) | 3.2 (dio_jump) |
| 2018 (April 2019) | 3.2 (receivables) | 1.0 |

### Narrative check

No `ANTHROPIC_API_KEY` was set, so I (Claude, in a Claude Code session) applied `FULL_PROMPT` +
`OUTPUT_CONTRACT` to the panel (as printed + like-for-like variant) and the management reports myself,
once per window. Answers: `labels/wirecard_claude_in_session{_to2016,_to2017,}.json`, each marked as
produced in-session. **Caveat: I knew how the story ends, so this is not a blind test.**
`python wirecard.py --llm` is the clean test when a key is available. `fl.verify` passes every gap:
5 of 5 quotes found word for word (all under 15 words), every number found in the panel.

| Gap | Pattern | Sev. | Numbers | Management said |
|---|---|---|---|---|
| G4 | round_tripping | 6.5 | revenue +35.3%, receivables +46.5% (2018); M-Score -2.48 | "did not produce any findings having a material impact" (AR 2018, on the Singapore whistle-blower probe) |
| G1 | receivables_quality_deterioration | 6.0 | trade receivables +60% / +68% vs revenue +28% / +33%; trade DSO 43 to 68 days (2014-16) | "outstanding receivables are continually tracked" (AR 2015) |
| G3 | receivables_quality_deterioration | 5.5 | receivables +46.5% vs revenue +35.3%; DSO 174 to 189 days (2018) | "Receivables and liabilities from acquiring are transitory in nature" (AR 2018) |
| G2 | receivables_quality_deterioration | 5.0 | like-for-like cash conversion 1.25 to 1.00 (2016); printed 2.17 (2017) inflated by bank deposits | "had a comfortable volume of own liquidity to meet its payment obligations" (AR 2016) |
| G5 | none_yet | 5.0 | LVGI 1.10 / 1.05: debt up faster than assets | "is currently being used for Merchant Cash Advance" (AR 2018: EUR 1.5bn of bank debt next to EUR 2.7bn of cash) |

Composite score and call: **4.5 "watch"** with reports to 2016, **4.5 "watch"** to 2017,
**6.5 "short"** to 2018 (figure: `figures/wirecard/08_gaps.png`).

What this means, honestly:
- The scores (Beneish, Altman, the 8 rules on printed numbers) **missed Wirecard** in 2016, 2017 and 2018.
- The signal that existed was in **definitions and words**: trade receivables outgrowing revenue once
  separated from the acquiring pass-through items, a company steering readers to its own "adjusted"
  cash flow, and, by April 2019, a round-tripping allegation closed with EUR 1.5m of corrections plus
  the cash-rich-but-borrowing puzzle. None of these proves fraud; each says "confirm the cash and the
  partner receivables with the banks and partners", which is what finally exposed it in 2020.
- Even at its highest the composite is 6.5, not 9. Before the 2019 press reports, a "watch" was the
  most this method could defend.

## Real companies (`companies.json`)

7 cases (Under Armour, MiMedx, Kraft Heinz, GE, Super Micro, Valeant, Synchronoss) + Wirecard,
each on the 5 fiscal years before the problem became public, and 11 industry peers.
