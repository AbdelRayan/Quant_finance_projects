# Project 11: portfolio risk report

Track 2, after [Project 10](../10_statement_analyzer/); builds on the risk engine of [Project 5](../05_monte_carlo/) (`qfp.montecarlo`) and the rebalancer of [Project 7](../07_portfolio_rebalancer/). Set up on 2026-12-07; instructions to follow.

- Shared Claude helper: `src/qfp/llm.py` (`ask(system, payload, as_json=True)`)
- Data: SEC EDGAR (`qfp.sec_data`), prices (`qfp.data.fetch_prices`), 10-year Treasury (`qfp.data.fred_series("DGS10")`); raw downloads cached in `data/cache/` (not committed)
- Outputs: `outputs/` in this folder
