# Quant Finance Projects

One-page summary of every project: [docs/PROJECT_SUMMARY.md](docs/PROJECT_SUMMARY.md). CV bullets: [docs/CV_NOTES.md](docs/CV_NOTES.md).

A portfolio of quantitative finance projects, built step by step: each one
starts from an idea, tests it honestly, and explains what the results do and
don't show.

Every project follows the same discipline: a written hypothesis with a rejection
rule, an in-sample / out-of-sample split, causal (look-ahead-free) signals,
trading costs, and an honest verdict, including when the idea fails.

| # | Project | Question | Finding | Skills |
|---|---|---|---|---|
| 1 | [Momentum backtest](projects/01_momentum_backtest/) | Do a 50/200-day MA crossover or 12-1 momentum beat buy and hold on 7 ETFs? | No on Sharpe (out of sample 0.60 and 0.74 vs 0.74; confidence intervals overlap). The MA filter cuts drawdowns in slow bear markets (2008: −10% vs −38%) but not fast crashes. Best in-sample parameters underperformed out of sample. | Data cleaning, look-ahead-free backtesting, costs, Sharpe inference, overfitting checks |
| 2 | [Theta-gamma coupling](projects/02_theta_gamma_coupling/) | Does a neuroscience phase-amplitude coupling signal, or a calendar (turn-of-month) version of it, predict returns? | No coupling with causal filters. Turn-of-month beat buy and hold in sample (Sharpe 0.58 vs 0.50) but not out of sample (0.39 vs 0.60): the effect faded after 2018. | Signal processing, causal FIR filters, surrogate tests, Bonferroni correction |
| 3 | [EMD rhythms](projects/03_emd_rhythms/) | Can empirical mode decomposition find real cycles in returns? | IMF periods match a pure-noise benchmark; only short-term (~3-day) reversal stands out. 11 of 87 coupled pairs in sample, 0 survived out of sample. | EMD/CEEMDAN, noise benchmarks, multiple testing |
| 4 | [Torus volume forecast](projects/04_torus_volume/) | Do cyclic (time-of-day, weekday, month) features forecast BTC 15-minute volume? | Daily shape + weekday + volume level beat the slot-average baseline by 12.5% (RMSE 0.703 vs 0.804); month cycle and interactions add nothing (ablation). | Feature engineering, OLS, ablation, crypto market data |
| 5 | [Monte Carlo risk](projects/05_monte_carlo/) | How much can a multi-asset portfolio lose, and can the risk model be trusted? | One-year VaR99 ≈ €22.5k on €100k; block bootstrap gives the largest ES99 (€28.3k). Normal VaR breached 58 times vs 22 expected; filtered historical simulation is best (32, Kupiec p = 0.05). 2008 replay (−33%) exceeds simulated ES. | Monte Carlo, bootstrap, VaR/ES, EWMA, Kupiec backtest, stress tests |
| 6 | [Earnings-call agent](projects/06_earnings_call_agent/) | Can an LLM turn an earnings call into tradeable NLP signals? | On Intel's Q2 2024 dividend-cut call the hedge-word count did not flag it (4.6 per 10k words vs 8.3 average); the LLM judgement fields did (sentiment 2.8/10, guidance lowered, Q&A defensiveness 5.0). On 36 calls (10 tickers, 2024) hedge-word rate explains none of the 5-day post-earnings move (R² < 0.01); Claude's sentiment explains 25% of the 5-day drawdown (permutation p = 0.003), and 24% with names and dates removed. | LLM structured output, regex counting, quote verification, real transcripts |
| 7 | [Portfolio rebalancer](projects/07_portfolio_rebalancer/) | Can a client say what they want in plain English and get safe, exact trades? | LLM turns words into rules; a convex optimiser picks trades and tax lots. Demo: volatility 17.5% → 11.3%, every rule passes; an impossible request returns the smallest relaxations instead of bad trades. | Convex optimisation (cvxpy), risk metrics, tax lots, LLM guardrails, Excel |
| 8 | [Forensic fraud detector](projects/08_forensic_fraud_detector/) | Would Beneish, Altman and accruals screens plus an LLM read of management's words have caught Wirecard and US accounting cases? | Scores missed Wirecard 2014-18 (M-Score never above -1.78, Altman safe); the narrative check found 5 code-verified receivables and cash gaps (composite 6.5 by 2018). On 18 US firms the M-Score flagged 28% of case-years vs 4% of peer-years, with clear misses (Kraft Heinz, Synchronoss). | Accounting ratios, SEC XBRL, PDF extraction, LLM verification |
| 9 | [Investment memo generator](projects/09_investment_memo/) | Can a ticker be turned into a first-draft investment memo where every number is traceable to SEC filings and a valuation done in code? | Memos for NVIDIA, Microsoft and Coca-Cola: 30/30 audited figures match the 10-K documents; 925 of 932 number citations (99.2%) match their input field; the draft view was identical across reruns (Hold, Hold, Avoid); without the 10-K text the memos write "Not provided" rather than guess. | SEC XBRL, DCF and reverse DCF, peer multiples, 10-K parsing, LLM output checks |
| 10 | [Financial statement analyzer](projects/10_statement_analyzer/) | Can a tool read messy multi-year statements, map their labels, and catch errors before anyone trusts the numbers? | On 5 statement sets with 10 injected errors each, tuned checks caught 19 of 20 errors (95%) on held-out files, with 2 flags per clean file (1.9% of checks); untuned defaults caught 85% with 9.5 false flags per file. On Under Armour 2014-16 (as first reported) it flagged receivables outgrowing revenue in both years. | Excel parsing, label normalisation, integrity and divergence checks, error injection, threshold tuning, LLM interpretation |

**In progress (Track 2):** [11 Portfolio risk](projects/11_portfolio_risk/), built on `llm.py` (Claude call plus number and quote checks) and real SEC, Yahoo and FRED data.

**Next:** mean-reversion pairs trading (cointegration, z-scores), options pricer, equity factor model, and a fundamental track (sector analysis, DCF, stock pitch).

## Layout

```
src/qfp/        shared code reused across projects
  data.py       fetch (yfinance, cached) and clean price data
  backtest.py   vectorised backtester with a one-day signal delay and costs
  metrics.py    CAGR, volatility, Sharpe, Sortino, drawdown, turnover
  pac.py        causal band-pass filters, phase-amplitude coupling, surrogates
  emd.py        empirical mode decomposition helpers and noise benchmark
  montecarlo.py portfolio simulation, VaR/ES, Kupiec test
  rebalance*.py optimiser, risk report, LLM layer, figures, Excel tracker (P7)
  forensic*.py  ratios, red flags, LLM gap check and verifier, figures (P8)
  sec_data.py   SEC EDGAR statements (as first reported) and 10-K MD&A text
  llm.py        shared Claude call that fails loudly, plus number and quote checks (P9+)
  rates.py      risk-free rate from FRED (10-year Treasury, DGS10) with a dated fallback
projects/       one folder per project, each with its own README write-up
tests/          pytest suite, including look-ahead bias checks
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # add ,memo for projects 9-11 (Claude, scikit-learn, Excel)
export ANTHROPIC_API_KEY=...       # projects 6-11; SEC data also needs SEC_USER_AGENT="Name email"
pytest
python projects/01_momentum_backtest/run.py   # each project has its own run script
```
