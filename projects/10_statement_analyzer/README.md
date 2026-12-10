# Project 10: Financial statement analyzer

Track 2, after [Project 9](../09_investment_memo/). It reuses the SEC loader (`qfp.sec_data`) and the
shared Claude helper (`qfp.llm`). The cross-statement divergence checks follow the logic of
[Project 8](../08_forensic_fraud_detector/).

```bash
python analyze.py data/clean/halden_FY24.xlsx
```

The tool reads a multi-year set of statements (balance sheet, income statement and cash flow, on any
sheets, in any layout). It maps the line labels to a standard list, then flags:

- statements that do not balance;
- missing or negative lines;
- large year-on-year swings;
- worsening ratios;
- items that grow out of line with each other.

Auditors, credit analysts and due-diligence teams do this before they trust a set of numbers.

Design rule: **code finds the anomalies, Claude only explains them.** Claude is used twice:

1. To map labels the rules cannot read, such as "Debtors" or "Stock". You see the mapping and confirm it
   before any check runs.
2. To turn the code's flags into plain language, possible explanations, severity and one question for
   management. Code then checks that it covered every flag and added no numbers.

## Headline result: error-injection test

- **Setup:** 5 clean statement files, with 10 known errors injected into each Excel file. The 5 error types
  from the guide each appear twice, with a fixed random seed:
  - assets increased by 500 (in the file's own unit) so the balance sheet no longer balances;
  - receivables inflated by 40%;
  - a sign flipped;
  - a subtotal row removed;
  - debt increased by 70%.
- **Tuning:** thresholds were tuned on 3 files (Halden, Apple, Coca-Cola) and tested on 2 files the tuning
  never saw (Walmart, Caterpillar).

| Thresholds | Files | Errors caught | Detection | Flags on clean files | False-positive rate (flags / checks run) |
|---|---|---|---|---|---|
| Guide defaults (untuned) | train (3) | 24 / 30 | 80.0% | 21 (7.0 per file) | 5.8% |
| Guide defaults (untuned) | **held-out (2)** | 17 / 20 | **85.0%** | 19 (9.5 per file) | **8.0%** |
| Tuned | train (3) | 28 / 30 | 93.3% | 3 (1.0 per file) | 0.9% |
| Tuned | **held-out (2)** | 19 / 20 | **95.0%** | 4 (2.0 per file) | **1.9%** |

![Detection results](outputs/detection_results.png)

Across all 5 files with tuned thresholds: **47 of 50 errors caught (94%)**, and 7 flags on the clean files
(1.4 per file, 1.3% of 544 checks run).

Source files: `outputs/detection_table.csv` and `outputs/detection_by_file.csv` (which errors were missed).
The test can be rerun with `python evaluate.py`.

**What tuning changed** (`thresholds_untuned.json` → `thresholds.json`):

- **Balance tolerance: from 0.5% of assets to 1.5 units of the file's own rounding.** A 500 break in a file
  kept in millions is 0.1% of Apple's or Walmart's assets, so a percentage tolerance misses it. All 8
  6 untuned misses of this kind are caught after tuning.
- **Year-on-year swing: from 25% on every line to 75%, except receivables and debt (25%).** Real companies
  move cash, payables and buybacks by more than 25% in normal years, and that produced most of the 40
  untuned flags on clean files.
- **The equity roll-forward and the cash tie (closing cash on the cash-flow statement vs balance-sheet
  cash) are switched off by tuning.** They are in the code, but on real filings they mostly flag ordinary
  items: other comprehensive income, stock compensation, minority interests and restricted cash. Without
  those lines in the file, the checks cannot tell an error from a normal reconciling item.

**What it still misses (3 of 50):** receivables inflated in the *first* year of the file (Halden 2022,
Apple FY2024, Walmart FY2024). The only trace is the following year's fall of about 20–25%, just under the
threshold.

A related limit of a growth-based check: an error repeated in two adjacent years cancels out. The test
therefore places same-item errors in the first and last years. This is noted, not hidden.

**Flags on the tuned clean files are real, not noise:**
- Apple's inventories +154% in FY2026.
- Caterpillar's cost of goods sold, which drops 79% in FY2024 in the SEC XBRL data. The tag changed
  definition, so this is a genuine data inconsistency.
- Receivables growing 13 points faster than revenue at Apple and Caterpillar.
- Walmart's buybacks +80%.

## Example terminal output

`python analyze.py data/injected/halden_FY24_injected.xlsx --yes --save example_halden_injected`
(excerpt; full output: [`outputs/example_halden_injected.svg`](outputs/example_halden_injected.svg) and `.txt`)

```
╭───────────────────────────── Statement analyzer ─────────────────────────────╮
│ halden_FY24_injected.xlsx · years 2022, 2023, 2024 · file units: thousands ·  │
│ 14 flags from 106 checks · labels: 15 by rule, 0 by Claude, 4 saved, 0 unmapped │
╰───────────────────────────────────────────────────────────────────────────────╯
 ID  Type              Item                       Year  Severity  Question for management
 F01 missing_line      total_current_liabilities         medium    Can you provide total current liabilities for each year ...
 F03 balance_mismatch  total_assets               2022  high      ...
 F05 sign_error        inventories                2022  high      ...
 F14 divergence        receivables                2024  high      How did revenue recognition, customer payment terms, and the
                                                                   bad-debt provision change in 2024 ...
Checks on Claude's answer: flags_covered 14/14, unknown_refs [], numbers_not_in_input []
```

The annotated Excel copy ([`outputs/halden_FY24_injected_annotated.xlsx`](outputs/halden_FY24_injected_annotated.xlsx))
marks every flagged cell in red (high), amber (medium) or yellow (low). It also adds three sheets:
- **Flags:** type, detail, severity, explanations and the question for management;
- **Ratios;**
- **Assessment:** Claude's 3-sentence view and its top 3 priorities.

Claude noticed something about the fictional Halden file without being told. Its margins and working-capital
days are identical every year, and it suggested the figures "are derived or templated rather than drawn from
actual records". That is true: they were generated.

## Real companies with known accounting problems (as first reported)

The data is from SEC XBRL, using the first-reported values (what an analyst had at the time), with tuned
thresholds.

| Company | Years | What later came out | Flags the analyzer raised |
|---|---|---|---|
| Super Micro Computer | FY2015–17 | Revenue recognition restated (SEC settlement 2020) | 7 flags. Inventory grew 64% vs 13% for cost of sales (FY2017); operating cash flow turned negative (FY2016–17); current liabilities +85%. Claude's top priority: inventory ageing and whether orders back it. |
| Under Armour | FY2014–16 | Pulled sales forward into 2015–16 (SEC settlement 2021) | 15 flags. **Receivables grew faster than revenue in both years**: +55% vs +29% (2015) and +44% vs +22% (2016). Payables doubled and debt more than doubled in 2016. Claude's top priority: receivables quality and revenue recognition. |
| Kraft Heinz | FY2016–18 | Restated cost savings and procurement accounting (SEC 2019–21) | 10 flags. Receivables +131% with revenue flat (2018); a 2017 net-income spike then a 2018 loss; the liabilities + equity sum is 3–6m short of the total. That gap is redeemable minority interest, which the file has no line for. |

The checks point an analyst at the right areas: receivables at Under Armour, inventory and cash at Super
Micro. They do not prove fraud: Kraft Heinz's 2018 receivables jump may largely reflect a change in how its
receivables financing is presented, which is exactly the kind of thing the follow-up question is meant to settle. Each question Claude adds is what a diligence team would ask next.

**Claude's answers, checked by code:**
- All 46 flags across the 4 runs were covered.
- No flag IDs were invented.
- Balance mismatches were always rated "high".
- One number is not in the input: "current ratio still above 2.8" for Under Armour. The ratios were 2.84 and
  above, so 2.8 is a rounding, not an invention.

## Test data

All files are in `data/`. The clean masters are never edited by hand; injected copies sit next to them.

| File | What it is | Messiness it tests |
|---|---|---|
| `clean/halden_FY24.xlsx` | Fictional Halden Ltd, exact (everything ties), EUR thousands | UK captions: Debtors, Stock, Trade creditors, Turnover; merged section headers |
| `clean/aapl_FY26.xlsx` | Apple FY2024–26, SEC XBRL | Columns as "September 2026", newest first |
| `clean/ko_FY25.xlsx` | Coca-Cola 2023–25 | **In thousands** while the others are in millions; a Notes column; CAPITALISED captions |
| `clean/wmt_FY26.xlsx` | Walmart FY2024–26 | "Total liabilities, redeemable noncontrolling interest, and equity"; no total-liabilities line |
| `clean/cat_FY25.xlsx` | Caterpillar 2023–25 | Labels in column B, "FY24" headers, oldest first, "Profit" for net income |
| `injected/*_injected.xlsx` + `*_errors.json` | The 10 errors per file and exactly where they are | |
| `cases/smci_FY17.xlsx`, `uaa_FY16.xlsx`, `khc_FY18.xlsx` | First-reported XBRL for the real cases | |
| `label_mapping.json` | Labels mapped by Claude and confirmed | |

**Label mapping:** of 160 labels in the 8 files, 144 (90%) are read by rules. The other 16 (12 distinct
captions) went to Claude, and **all 12 mappings were correct when I reviewed them**, for example:
- "Debtors" → receivables;
- "Profit" → net income;
- "Total liabilities, redeemable noncontrolling interest, and equity" → total liabilities and equity.

The mapping table is always shown. Without `--yes` the tool asks before running the checks, and confirmed
mappings are saved so the same caption is not sent again.

## Files

| File | What it is |
|---|---|
| `analyze.py` | The command-line tool (`--yes`, `--no-llm`, `--config`, `--save`) |
| `src/qfp/statements.py` | Parser, label rules, checks, ratios, error injection, detection rules |
| `make_test_files.py` | Builds the clean masters and the real-case files from SEC XBRL |
| `evaluate.py` | Injects the errors, tunes on the train files, writes the detection tables |
| `prompts/label_mapping.md`, `prompts/interpretation.md` | The two prompts, as written for the project |
| `prompts/output_shape.md` | One line so code can read the interpretation (a list of flags plus the two summary fields) |
| `thresholds.json`, `thresholds_untuned.json` | Tuned and starting thresholds, editable per item |

## Checks (all in code)

| Group | Checks |
|---|---|
| Integrity | Required lines present; assets = liabilities + equity; current + non-current = total assets; liabilities + equity = total; current ≤ total; no negative values where none are possible. Optional: equity roll-forward, cash tie. |
| Year-on-year | Swing above a per-item threshold, or a change of sign; optional materiality floor (share of total assets) |
| Divergence | Receivables growth minus revenue growth; inventory growth minus cost-of-sales growth; operating cash flow below half of net income for 2 years running |
| Ratios | Current ratio, debt/equity, DSO, inventory days, gross and operating margin, cash conversion. Ratio-change flags are optional. |

Units are read from the sheet ("In thousands", "Dollars in millions") and applied before any check. Years
are sorted oldest to newest whatever order the file uses.

## Limits

- Three years per file, so growth checks have only two steps. An error in the first year shows up only as
  next year's fall.
- The roll-forward and cash-tie checks need the reconciling lines (other comprehensive income, restricted
  cash, minority interests) to be useful on real filings. With them missing, they are off by default.
- The error types are the guide's five. Misclassifications between lines, or errors smaller than the
  thresholds, are not tested.
- The two Claude prompts can only explain what the code flagged. If the code misses something, the report
  misses it too.
