# Project 9: Investment memo generator

Track 2, after [Project 8](../08_forensic_fraud_detector/): it reuses the SEC loader from Project 8
(`qfp.sec_data`) and the shared Claude helper (`qfp.llm`).

You type a ticker and get a first-draft investment memo as HTML and PDF. The memo has these parts:
thesis, risks, catalysts, valuation, a draft view (Accumulate / Hold / Avoid), and open questions.

The design rule is that code does the numbers and the language model only writes the words:

- Every financial figure comes from SEC filings.
- Every valuation is computed in Python.
- Every number in the memo carries a source tag, and code checks each one.

**Educational project. Not investment advice.**

## Results at a glance

| | NVIDIA (NVDA) | Microsoft (MSFT) | Coca-Cola (KO) |
|---|---|---|---|
| Memo | [HTML](outputs/NVDA/memo.html) · [PDF](outputs/NVDA/memo.pdf) | [HTML](outputs/MSFT/memo.html) · [PDF](outputs/MSFT/memo.pdf) | [HTML](outputs/KO/memo.html) · [PDF](outputs/KO/memo.pdf) |
| Price (7 Dec 2026) | 127.60 | 458.87 | 96.54 |
| DCF bear / base / bull (USD per share) | 47 / 66 / 89 | 131 / 270 / 386 | 12 / 51 / 85 |
| Growth the price implies (reverse DCF, 5 yrs) | 39.1% a year | 28.0% | 19.8% |
| Peer median, implied price: EV/Sales · P/E | 141 · 275 | 179 · 357 | 22 · 90 |
| Draft view: main memo + 3 reruns | Hold ×4 | Hold ×4 | Avoid ×4 |
| Draft view without the 10-K text | Hold | **Avoid** | Avoid |
| Number citations matching the inputs (main memo) | 49/49 | 51/51 | 67/68 |
| 10-K fact-check (10 numbers each) | 10/10 | 10/10 | 10/10 |

**Accuracy audit:**
- **10-K fact-check: 30 of 30 numbers (100%) match the 10-K documents themselves.** The method is
  described under "Testing" below.
- **Citations: 925 of 932 number citations (99.2%) match the input field they cite,** across all 15
  memos generated. All 29 quotes are word for word in the 10-K text.

All three DCFs come out below the share price. This is a result of the assumptions, not a market call:
- the risk-free rate is 5.08%, and with a 5% equity risk premium that gives WACCs of 7.4–14.5%;
- growth runs for only 5 years before the terminal rate.

That is why the reverse DCF (growth the price implies) is the more useful line in each memo. All three
memos say this themselves.

## How it works

```
Ticker -> SEC EDGAR XBRL (5 fiscal years) + Yahoo Finance (price, shares, beta) + FRED (10-yr Treasury)
       -> Python valuation: DCF bear/base/bull, reverse DCF, 5 peers' EV/Sales and P/E, WACC x growth table
       -> latest 10-K: Item 1 Business, Item 1A Risk Factors, Item 7 MD&A (first 8,000 words each)
       -> Claude (prompt.md as system prompt, the three inputs as JSON) -> memo in Markdown
       -> code checks: sections, word count, every cited number, every number, every quote
       -> HTML + PDF with a 5-year table, revenue/margin chart, football field, sensitivity table
```

| File | What it is |
|---|---|
| `prompt.md` | The memo prompt, exactly as written for this project, loaded as the system prompt |
| `output_contract.md` | Four lines appended to the prompt. They only fix how sources are spelled (`[COMPANY_DATA.revenue FY2026]`, not `[CD...]`) so code can check them. The first NVIDIA run used abbreviations, which is why this file exists. |
| `peers.json` | Five same-industry peers per company, chosen before looking at any multiples |
| `run.py` | The pipeline and the tests (`--no-llm`, `--runs 3`, `--no-filing`, `--audit`, `--reverify`) |
| `src/qfp/memo.py` | Financial table, DCF, reverse DCF, WACC, peer multiples, 10-K sections, citation checker |
| `outputs/<TICKER>/` | `inputs.json` (everything the model saw), `memo.md/.html/.pdf`, reruns, `checks*.json`, charts |
| `outputs/summary.csv` | One line per memo: view, words, citations, quotes, "Not provided" count, 10-K audit |

```bash
pip install -e ".[memo]"            # SEC_USER_AGENT and ANTHROPIC_API_KEY set in the shell
python run.py NVDA --audit          # data, valuation, memo, checks, HTML/PDF, 10-K fact-check
python run.py NVDA --reuse --runs 3 # consistency test on the same inputs
python run.py NVDA --reuse --no-filing   # hallucination test
python run.py --reverify            # re-check every saved memo, rebuild HTML/PDF, write outputs/summary.csv
```

## Data

- **Financials:** SEC EDGAR XBRL company facts.
  - Every candidate tag is read, and the latest filed value is taken for each fiscal year, so restated
    figures are used.
  - Fiscal years are labelled by the year they end, as the companies name them: NVIDIA's year ending
    25 Jan 2026 is FY2026, and Microsoft's year ending 30 Jun 2026 is FY2026.
  - Units are USD millions.
- **Market data:** price, shares outstanding, 52-week range and 5-year monthly beta from Yahoo Finance
  (yfinance), on the run date.
- **Risk-free rate:** FRED DGS10, the 10-year Treasury yield, 5.08% on 3 Dec 2026.
- **Peers:** each peer's own latest fiscal year from EDGAR, plus its Yahoo market cap. Fiscal years do not
  line up: Oracle's ends in May, Qualcomm's in September, Marvell's in January. The peer table in each
  memo shows every fiscal-year end.
- **Data gaps the code found and flags in `COMPANY_DATA.data_gaps`:**
  - NVIDIA's FY2026 XBRL has no current marketable-securities value, although FY2025 has one
    (USD 34.6bn). The 10-K text gives USD 51.9bn. Net cash is therefore understated by about USD 2 per
    share. The NVIDIA memo spotted this itself from the MD&A text and says so.
  - Coca-Cola's FY2025 XBRL has no current marketable-securities value either.

## Valuation assumptions (and why)

| Assumption | Value | Why |
|---|---|---|
| Starting FCF | Median FCF margin of the 5 years x latest revenue | Coca-Cola's FCF fell from USD 9.7bn (FY2023) to 4.7–5.3bn in FY2024–25 because of a one-off payment, and Microsoft's capex doubled. One year should not set the whole DCF. The bear case starts from the lower of latest and normalised FCF. |
| Base growth (5 years) | Company's own revenue CAGR over the 5 years, clipped to 2–20% | Anchored on its history, not a forecast. The clip stops NVIDIA's 68% CAGR from being projected forward. |
| Bear / bull growth | base −6 pts / base +6 pts (max 30%) | A symmetric range around the base |
| Terminal growth | 2.0% / 2.5% / 3.0% | Below long-run nominal GDP and below the risk-free rate |
| Cost of equity | 10-yr Treasury + beta x 5% equity risk premium | CAPM. Beta is Blume-adjusted (2/3 raw + 1/3), because raw betas drift toward 1 (NVIDIA 2.32 → 1.88, Coca-Cola 0.26 → 0.51) |
| Cost of debt, tax | Treasury + 1 pt; 21% | Investment-grade spread; US federal rate |
| WACC bear / bull | base +1 pt / base −0.5 pt | Cheaper capital in the bull case |
| Net debt | Long-term debt − cash − short-term investments − marketable securities | NVIDIA and Microsoft hold large liquid portfolios |
| Shares | Current shares outstanding (Yahoo) | The price is per current share |
| Peers | EV/Sales and P/E median, 25th–75th percentile | Loss-makers get no P/E (Intel) |

The sensitivity table in each memo shows DCF value per share for WACC ±2 points against growth ±4 points.

## Testing and validation

1. **Fact-check against the 10-K documents: 30/30.**
   - For each company, `--audit` takes the USD figures the memo cites from `COMPANY_DATA`: 6 for NVIDIA,
     7 for Microsoft and 7 for Coca-Cola. It tops up to 10 with the latest year's other line items.
   - It then downloads the 10-K for that fiscal year from EDGAR and searches the document for the
     figure as printed (e.g. "215,938").
   - All 30 were found. The 20 that the memos cite are therefore traced from memo to input to the filing
     itself.
2. **Citations and numbers: 925 of 932 number citations (99.2%) match the field they cite,** across 15
   memos. Two numbers appear nowhere in the inputs. I checked all 9 flags by hand:
   - **One real error.** A Microsoft rerun says the price is "41.2% above what the base case supports".
     41.2% is how far the base case is *below* the price; the price is 70% above the base case. The
     checker caught it.
   - **One derived number.** NVIDIA's "gross margin slipped 3.9 points" is 75.0 − 71.1, computed by the
     model.
   - **One sign convention.** "Net cash of USD 2,137m" is reported against a net-debt field of −2,137.
   - **Six artefacts of the checker.** It reads "2%-20%" as −20, and a list number as a value.
3. **Hallucination test (`--no-filing`): passed.**
   - With FILING_TEXT removed, all three memos write "Not provided" for the business description,
     segments and 10-K-based risks (4–7 times each). They build the memo from the numbers alone.
   - No FILING_TEXT-style facts are invented: zero quotes, and 1 untraceable number in 3 memos.
   - **Microsoft's view moves from Hold to Avoid without the text.** The 10-K text is what kept it at
     Hold, so the words change the conclusion.
4. **Consistency (3 reruns on identical inputs): stable.**
   - The draft view is the same in all 4 memos per company: NVIDIA Hold, Microsoft Hold, Coca-Cola Avoid.
   - Wording and length vary (825–1,028 words).
5. **Structure:** all 15 memos have exactly the 8 sections in order.
   - **The 900-word limit was broken in 9 of 15 memos** (up to 1,028 words). The model treats it loosely
     even after the contract line. A second pass to shorten the memo, or a hard cut, would fix this.
6. **Sensitivity:** the WACC x growth table is in every memo and in `outputs/<T>/sensitivity.csv`.
7. **Unit tests** (`tests/test_memo.py`, no network) cover:
   - the DCF against a hand calculation;
   - the reverse DCF recovering its input;
   - scenario and sensitivity ordering, and WACC and beta;
   - peer multiples and implied prices, and normalised FCF;
   - 10-K item extraction (table of contents and cross-references skipped);
   - the citation checker (units, peer rows, a mismatch and a made-up field).

## What the 10-K extraction needed

10-K layouts differ, and a simple "Item 1A ... Item 1B" search fails in three ways:
- it lands in the table of contents;
- it lands in cross-references ("see Item 1A. Risk Factors") in the middle of a sentence;
- it misses split titles ("ITEM 1A. RIS K FACTORS" in Microsoft's filing).

The extractor takes the longest stretch between headings that start a line. The tests cover all three
cases. The risk-factor sections run to 11,800–17,200 words, so only the first 8,000 are passed to the
model.

## Limits

- One run date: prices, betas and peer market caps change daily, so the memo is a snapshot.
- The DCF is deliberately simple (5 years of FCF growth plus a terminal value, with no explicit margin or
  capex build). The memos themselves ask for a fuller model in their open questions.
- The peer sets are judgment calls. Microsoft's peers are cheaper software and IT firms, so their median
  EV/Sales of 3.9x is far below Microsoft's own 10.2x.
- The 10-K audit checks that figures are printed in the filing. It cannot tell if a figure sits in the
  right row; the latest-filed XBRL tag is trusted for that.
