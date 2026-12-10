# Quant finance projects: one-page summary

Abdel Rayan · github.com/AbdelRayan/Quant_finance_projects · updated 2026-11-30

Every project follows the same rules. It starts with a written hypothesis and a rule for rejecting
it. Signals use only past data, trading costs are included, and the test period is kept apart from
the period used to build the idea. Each one ends with an honest verdict, including when the idea
fails. Where an LLM is used, code does the maths and checks the model's quotes and numbers.

## Track 1: systematic strategies and risk

| # | What I built | Data | What I found |
|---|---|---|---|
| 1 | Momentum backtester: 50/200-day moving-average crossover and 12-1 momentum, one-day signal delay, 5 bps costs | 7 ETFs (SPY, QQQ, IWM, EFA, EEM, TLT, GLD), daily, 2005 onward (yfinance) | Neither beats buy and hold on Sharpe out of sample (0.60 and 0.74 vs 0.74; the confidence intervals overlap). The MA filter cut the 2008 loss from -38% to -10% but did not help in the fast Covid crash. The best in-sample settings did worse out of sample. |
| 2 | Phase-amplitude coupling from neuroscience applied to returns; turn-of-month trading rule | Same 7 ETFs, 2005-2025 | No coupling with causal filters. Turn-of-month beat buy and hold in sample (Sharpe 0.58 vs 0.50) but not after 2018 (0.39 vs 0.60). |
| 3 | Empirical mode decomposition with a shuffled-noise benchmark and out-of-sample coupling test | Same 7 ETFs | The cycles it finds match pure noise. Only a 1-3 day reversal is real. 11 coupled pairs in sample, 0 out of sample. |
| 4 | 15-minute volume forecast from cyclic (time-of-day, weekday, month) features, with ablation | BTCUSDT 15-minute klines, Binance, 2021-2025 | 12.5% lower error than the industry slot-average baseline (RMSE 0.703 vs 0.804). The month cycle adds nothing. |
| 5 | Monte Carlo risk engine: normal, bootstrap and block bootstrap, VaR/ES, EWMA and filtered historical VaR, Kupiec backtest, stress tests | 7-ETF portfolio, daily, 2005-2026 | 1-year VaR99 is about EUR 22.5k on EUR 100k. Normal VaR breached 58 times vs 22 expected; filtered historical simulation was best (32). Replaying 2008 (-33%) is worse than the simulated ES. |

## Track 2: AI agents on real analyst workflows

| # | What I built | Data | What I found |
|---|---|---|---|
| 6 | Earnings-call agent (Claude API) and an event study of its signals vs post-earnings returns. Code counts hedge words and verifies every quote; the LLM scores sentiment, guidance, capex and Q&A defensiveness into a fixed JSON schema | S&P 500 transcripts dataset (about 33k calls, 2005-2025); Intel 2015-2024; 40 calls of 10 tickers in 2024 with Yahoo prices | On Intel's Q2 2024 dividend-cut call the hedge-word count missed it (4.6 per 10k words vs an 8.3 average). The LLM fields caught it: sentiment 2.8/10, guidance lowered. Event study on 36 calls (10 tickers, 2024): hedge-word rate explains none of the post-earnings move (R² < 0.01); Claude's sentiment explains 25% of the 5-day drawdown (permutation p = 0.003), 24% on anonymised transcripts; mostly between companies. |
| 7 | Conversational portfolio rebalancer. Claude turns a client's sentence into validated rules; a convex optimiser (cvxpy) picks trades and tax lots; code checks every rule; impossible requests get the smallest relaxation | 12-stock, $2.4M demo portfolio with tax lots, synthetic prices (live Yahoo prices optional) | 10 trades: volatility 17.5% to 11.3%, beta 0.93 to 0.64, tracking error 7.3% to 1.4%, all 8 rules pass. For an impossible request it returns two feasible alternatives instead of bad trades. |
| 8 | Forensic accounting screen: Beneish M-Score, Altman Z, accruals, 8 red-flag rules, plus an LLM read of management's words. Code verifies every quote and number | 2014-2018 Wirecard annual reports (159 hand-sourced cells); SEC EDGAR 10-K data for 7 US accounting cases and 11 peers | The scores missed Wirecard: M-Score never above -1.78, Altman "safe". The narrative check found 5 verified receivables and cash gaps (score 6.5 by 2018). On US firms the M-Score flagged 28% of case-years vs 4% of peer-years, with clear misses (Kraft Heinz, Synchronoss). |
| 9 | Investment memo generator: ticker in, first-draft memo out (thesis, risks, catalysts, valuation, draft view). Financials from SEC filings, DCF / reverse DCF / peer multiples in Python, Claude writes the text with a source tag on every number, code checks every tag | SEC EDGAR XBRL and 10-K text, Yahoo Finance, FRED 10-year Treasury; NVIDIA, Microsoft, Coca-Cola with 5 peers each | 30/30 audited figures match the 10-K documents; 925 of 932 number citations (99.2%) match their input; draft view stable across 3 reruns; without the 10-K text it writes "Not provided" (Microsoft's view moves Hold to Avoid). The word limit was missed in 9 of 15 memos. |
| 10 | Financial statement analyzer (command line): parses multi-year Excel statements in any layout, maps labels (rules, Claude for the rest, confirmed by the user), runs balance, subtotal, sign, year-on-year, ratio and divergence checks in code; Claude explains the flags and code checks its answer | Fictional Halden plus Apple, Coca-Cola, Walmart, Caterpillar from SEC XBRL in deliberately different formats; Super Micro, Under Armour, Kraft Heinz as first reported | 10 injected errors per file: 95% caught on held-out files after tuning (85% untuned), 2 flags per clean file (from 9.5). Under Armour: receivables outgrew revenue in both pre-probe years. |

## What ties them together

- **Honest testing.** Four of the five strategy ideas failed out of sample, and the write-ups say so.
- **Code does the maths, the LLM does the words.** In projects 6-8 every number the model quotes is
  checked against the computed data and every quote against the source text.
- **Real data plumbing.** yfinance, Binance archives, SEC XBRL, PDF annual reports (including a
  repaired font encoding), Hugging Face transcripts.

## Next (to be added here as they are done)

- In progress, Track 2: Project 11 portfolio risk (row goes in the Track 2 table when finished).
- Pairs trading (cointegration), options pricer, equity factor model.
- Fundamental track: sector analysis, DCF, stock pitch.
- Project 6: more companies and years, to test the within-company effect.
- Project 8: forward returns of flagged names vs sector.
