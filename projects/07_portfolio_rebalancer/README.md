# Project 7: conversational portfolio rebalancer

Goal: tell the tool what you own and what you want in plain English ("tech is too big, don't
sell my Apple, keep gains under $450k"), and get back the exact trades, the risk report before
and after, the tax bill, a check of every rule you gave, how to place the orders, and the
paragraph a wealth manager would send the client. If the wish list is impossible, it says so and
shows the smallest change that would make it possible.

It starts from a one-shot prompt (`FULL_PROMPT` in `src/qfp/rebalance_llm.py`) where the LLM
does everything, including the maths. This project splits that prompt in two.

## Design rule: code does the maths, the LLM does the words

| Step | Who | Why |
|---|---|---|
| Read the client's sentence into rules (a "constraint spec") | **LLM** | Language is what LLMs are good at. The spec is then checked by `validate_spec` (known tickers, known sectors, weights between 0 and 1). |
| Weights, returns, volatility, Sharpe, Sortino, drawdown, tracking error, beta, factor tilts | **Code** | Exact and repeatable. |
| Which trades, how many shares, which tax lots to sell | **Code** (convex optimiser, `cvxpy`) | An LLM cannot guarantee that 8 constraints hold at once; an optimiser can, or can prove they cannot. |
| Check every rule after rounding to whole shares | **Code** | The check is the point of the fiduciary prompt; it must not be self-graded. |
| If impossible: what to relax | **Code** (bisection + an "elastic" version of the problem) | "Infeasible" is a mathematical fact, not a judgement. |
| One sentence per trade, the client paragraph | **LLM** | Every number it quotes is checked against the proposal (`unsupported_numbers`). |
| One-shot prompt for comparison | **LLM**, audited by code | `audit_llm_proposal` recomputes its trades, cash and constraints. |

## The prompt, broken into tasks (plain words)

| Prompt field | What it means | How it is computed |
|---|---|---|
| inputs: portfolio state | What you own: shares per holding, bought when and at what price (tax lots), weights, sectors | `portfolio_state()` → `outputs/portfolio_state.json` |
| inputs: market data | Prices, beta (how much a stock moves when the market moves 1%), 90-day correlations (do two holdings move together?) | `market_data()` → `outputs/market_data.json` |
| `proposed_trades` | Buy/sell, shares, dollars, change in weight, one-line reason | Optimiser stays close to the client's benchmark (policy mix) while paying little in costs and taxes, subject to the rules. Then whole shares. |
| `pre_post_metrics` | The risk report before and after | Expected return = CAPM (4% cash + beta × 5%). Volatility, tracking error from a 1-year covariance matrix. Sortino and max drawdown replay 3 years of history with today's weights. Concentration = top-5 holdings. |
| `sector_exposures_pre_post` | Share of money in each industry, vs the benchmark | Sum of weights per sector. |
| `factor_exposures` | Investing style: growth, value, momentum, quality, low volatility, size | Weighted z-scores of each stock, minus the benchmark's. Momentum and low-vol from prices; value/growth/quality from the security file. |
| `tax_impact_estimate` | Gain or loss on each tax lot sold, estimated tax, wash-sale flags | The optimiser chooses lots (gains taxed 20% long-term, 37% short-term). A loss is flagged if the same ticker was bought within 30 days. |
| `constraint_compliance_check` | Each rule: limit, value after, buffer, pass/fail | Recomputed from the final whole-share holdings. |
| `execution_notes` | Order of trading and order type | Sells first. Order size vs average daily volume: under 1% marketable limit, 1 to 5% VWAP, over 5% "thin", worked over days at ≤10% of volume a day. |
| `one_paragraph_rationale` | The note to the client | LLM, from the computed facts (a template is used offline). |
| `constraint_relaxation_proposal` | If impossible: what to change | For each limit alone, the smallest change that works (bisection). If no single change works, an elastic problem finds the smallest joint change, twice: once keeping the client's do-not-sell rules, once allowed to bend them. |

## Demo results (synthetic prices, `make_demo_data.py`)

Client: $2.36M, bought three years ago at a 60/30/7/3 policy mix (stocks/bonds/gold/cash).
The winners grew: technology is now 41% (policy 22%), Nvidia 18.7% (policy 6%), bonds 15.5% (policy 30%).

**Request 1, feasible** (`requests/01_trim_tech.json`): tech ≤ 22%, any stock ≤ 8%, don't sell
Apple, sell all Exxon, cash ≥ 3%, beta ≤ 0.75, realised gains ≤ $450k, no short-term gains.
10 trades: sell $593k (mostly Nvidia and Microsoft), buy $404k (mostly bonds and gold).

| | Before | After |
|---|---|---|
| Volatility | 17.5% | 11.3% |
| Beta | 0.93 | 0.64 |
| Tracking error vs policy | 7.3% | 1.4% |
| Max drawdown (3-year replay) | −19.8% | −13.4% |
| Top-5 holdings | 68% | 57% |
| Expected return (CAPM) | 8.7% | 7.2% |
| Sharpe | 0.27 | 0.28 |

Net realised gain $423k, estimated tax $85k. All 8 rules pass; the binding ones (stock cap,
tech cap) have 0.2-point buffers. One wash-sale flag: selling the old Exxon lot at a loss 18
days after buying more Exxon. Ardent Motion (a thin small cap) takes about 2 days to buy.

**Request 2, impossible** (`requests/02_crash_proof.json`): beta < 0.5, volatility < 9%, don't sell
Nvidia or Microsoft, trade at most 10%. Nvidia and Microsoft alone are a third of the portfolio
with betas near 1.7 and 1.1, so no trade list meets all four. Options:
1. Keep every rule, loosen the limits: beta 0.71, volatility 15% (5 trades).
2. Allow selling some Nvidia: beta 0.62, volatility 11.5% (3 trades).

## Figures (`figures/<request>/`)

All of them, with plain-words notes, in `rebalancer_explainer.html` (open it locally, or the published copy: https://claude.ai/artifact/FTjXyq7UzJYeqPFoCPJ3nP).

| File | Field | How to read it |
|---|---|---|
| `01_drift` | input | Dot = weight today, ring = benchmark weight. Orange line: grew above target. |
| `02_correlations` | input | Red = holdings move together (no diversification), blue = move opposite. |
| `03_risk_vs_money` | input / result | Grey = share of money, orange = share of risk. Nvidia is 19% of the money but 44% of the risk. |
| `04_proposed_trades` | `proposed_trades` | Sells left, buys right, with shares and change in weight. |
| `05_pre_post_metrics` | `pre_post_metrics` | Grey before, blue after, green/red note says whether it improved. |
| `06_sector_exposures` | `sector_exposures_pre_post` | Black tick = benchmark, dashed = your cap. |
| `07_factor_exposures` | `factor_exposures` | Arrow from before to after; 0 = same style as the benchmark. |
| `08_tax_impact` | `tax_impact_estimate` | One bar per lot sold; hatched = held under a year; red text = wash-sale risk. |
| `09_constraint_compliance` | `constraint_compliance_check` | Each rule on its own scale; shaded = not allowed; buffer on the right. |
| `10_execution_notes` | `execution_notes` | Top to bottom = trading order; far right = hard to trade. |
| `04_constraint_relaxation` | `constraint_relaxation_proposal` | Red = what you asked, green = the smallest value that works. |

## Excel tracker

`outputs/portfolio_tracker.xlsx`: Holdings (shares × price, weights, drift vs policy, and a live
price column using Excel 365's `STOCKHISTORY`), Prices, Returns and Risk as Excel formulas
(1-year return, volatility, beta via `SLOPE`), and the Proposal sheet.

## Run

```bash
pip install -e ".[rebalance]"
python projects/07_portfolio_rebalancer/run.py                  # offline, uses the reference specs
python projects/07_portfolio_rebalancer/run.py --llm            # Claude reads the requests and writes the text
python projects/07_portfolio_rebalancer/run.py --full-llm       # also the one-shot prompt, audited
python projects/07_portfolio_rebalancer/run.py --llm --request "Cut my tech to 25% and keep 5% cash"
python projects/07_portfolio_rebalancer/run.py --live           # real Yahoo prices (needs internet, not ARDM)
```

`--llm` needs `pip install anthropic` and an API key (`ANTHROPIC_API_KEY` or `ant auth login`).

## Limits, honestly

- Prices are synthetic (real tickers, simulated paths); Ardent Motion is fictional. `--live`
  swaps in real prices, but then replace the demo lots in `portfolio.json` with real holdings.
- Expected return is a CAPM assumption, so Sharpe barely moves when risk falls: lower beta means
  lower assumed return too. A real desk would plug in its own return forecasts.
- Tax is simplified: US rates, no state tax, losses only offset gains of the same term, no tax-loss
  harvesting (selling at a loss earns no credit in the optimiser, so it never "sells and buys back").
- The risk model is one year of daily data with light shrinkage; the drawdown is a replay, not a forecast.

## Next steps

1. Run `--llm` on 20 varied client sentences and score Claude's specs against hand-written ones.
2. Run `--full-llm` on the same requests: how often does the one-shot prompt break its own constraints?
3. Real holdings and live prices on the Mac; a small chat loop so the client can reply "OK, option 2".
