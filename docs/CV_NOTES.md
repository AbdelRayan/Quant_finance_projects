# CV notes: how to present these projects

Each bullet follows three parts, in this order:

1. **Method:** what was built and how AI or code was used, with real data.
2. **Application:** the analyst task it does (earnings calls, portfolio management, forensic accounting).
3. **Result:** one number that proves it was built and tested.

Put the GitHub link next to the section heading. A recruiter or interviewer can open the repo,
so **every number in a bullet must appear in the repo's results**. If it doesn't, the bullet hurts
more than it helps. See "Before you use the draft bullets" below.

## Bullets you can use now (every number is in the repo)

**AI agents for analyst workflows**

- **Earnings calls (Project 6).** Built an earnings-call analyst agent on the Claude API that turns a transcript
  into a fixed JSON of signals (sentiment, guidance, capex, Q&A defensiveness); code counts hedge
  words and verifies every quote. Ran an event study on 40 calls (10 tickers, 2024) against
  post-earnings abnormal returns and found hedge-word frequency explains none of the 5-day drawdown
  (R² < 0.01). On Intel's dividend-cut call the LLM fields caught what word counts missed
  (sentiment 2.8/10, guidance lowered).
- **Rebalancing (Project 7).** Designed a conversational portfolio rebalancing assistant: Claude converts a client's
  plain-English request into validated constraints, and a convex optimiser (cvxpy) builds the trade
  list across sector caps, beta, tax-lot gains and do-not-sell rules. On a 12-stock, $2.4M portfolio
  it cut tracking error from 7.3% to 1.4% and beta from 0.93 to 0.64 with all 8 rules passing, and
  answered an infeasible request with the smallest feasible relaxation.
- **Forensic accounting (Project 8).** Built a forensic accounting screen combining Beneish M-Score, Altman Z and accruals with
  a code-verified LLM read of management's commentary. Tested it on SEC 10-K data for 18 US companies:
  the M-Score flagged 28% of pre-scandal case-years vs 4% of peer-years. On Wirecard's 2014-18
  reports, the scores missed the fraud while the narrative check raised 5 verified receivables and cash gaps.

**Systematic strategies and risk**

- **Monte Carlo risk (Project 5).** Built a Monte Carlo risk engine (bootstrap, block bootstrap, EWMA and filtered historical VaR)
  for a 7-ETF portfolio and backtested 1-day VaR99 over 2,220 days. Normal VaR breached 58 times vs
  22 expected, and filtered historical simulation came closest (32, Kupiec p = 0.05).
- **Momentum (Project 1).** Backtested momentum and moving-average strategies on 7 ETFs (2005-2026) with no look-ahead
  bias, trading costs and out-of-sample tests. Showed neither beats buy and hold on Sharpe, while the MA
  filter cut the 2008 drawdown from -38% to -10%.
- **Volume forecast (Project 4).** Forecast Bitcoin 15-minute trading volume from cyclic time features, 12.5% more accurate
  than the industry slot-average baseline (RMSE 0.703 vs 0.804), with ablations showing which features matter.
- **Signal research (Projects 2-3).** Applied neuroscience signal processing (phase-amplitude coupling, empirical mode decomposition)
  to ETF returns with causal filters and multiple-testing control. The in-sample coupling (11 pairs) did
  not survive out of sample, and the write-up reports this as the finding.

## Before you use the draft bullets

These three drafts are well written. But some of their numbers are not results the projects have
produced yet:

| Draft claim | What the repo has today | To make it true |
|---|---|---|
| P6: "40 transcripts across 10 tickers", "regressed sentiment against post-earnings returns", "R² = 0.34" | **Done 2026-11-30:** 40 calls, 10 tickers, regression on 1-day, 5-day and 5-day drawdown. Hedge-word frequency: R² 0.000-0.007, no p below 0.37. The draft's "significant, R² = 0.34" is not supported; use the null result (bullet above) | Optional: `cross_section.py --llm` adds Claude's sentiment scores (needs an API key); report whatever it gives |
| P7: "real-time market data", "25-position portfolio" | Synthetic prices (a live Yahoo option exists but wasn't used for the results); 12 positions | Run `run.py --live` on a 25-position portfolio and report those numbers |
| P8: "flagged 7 high-risk names from a 20-company universe", "3 of 7 underperformed sector by >25% over 12 months" | 18 US companies + Wirecard. The 7 cases were picked because they were known scandals, not flagged by the screen. No forward-return backtest | Rank all names by the screen, take the flagged ones, and measure their 12-month return vs a sector ETF after each 10-K date |

The P8 run is about a day of work, and I can do it. Use whatever number they produce,
even if it is smaller than the draft's. A modest true number you can explain in an interview is
worth more than a strong one you can't reproduce.

## Rule for future projects

When a project is finished, add one bullet here and one row to `docs/PROJECT_SUMMARY.md`, using
the same three parts and only numbers from that project's README.

### How to talk about a null result (P6)

"I tested whether hedging language predicts the post-earnings move. On 40 calls it doesn't: hedge
rates are a company's speaking style (P&G and JPMorgan always hedge), and the biggest drops (Intel,
Nike) were announced in plain words. That's why the agent's LLM judgement fields matter more than word
counts." This shows hypothesis testing and honest reporting, which interviewers look for.
