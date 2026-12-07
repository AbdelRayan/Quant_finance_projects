# Project 10: financial statement analyzer

Track 2, after [Project 9](../09_investment_memo/); builds on the ratio code of [Project 8](../08_forensic_fraud_detector/) (`qfp.forensic`) and `qfp.sec_data`. Set up on 2026-12-07; instructions to follow.

- Shared Claude helper: `src/qfp/llm.py` (`ask(system, payload, as_json=True)`)
- Data: SEC EDGAR (`qfp.sec_data`), prices (`qfp.data.fetch_prices`), 10-year Treasury (`qfp.data.fred_series("DGS10")`); raw downloads cached in `data/cache/` (not committed)
- Outputs: `outputs/` in this folder
