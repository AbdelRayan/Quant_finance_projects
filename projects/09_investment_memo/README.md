# Project 9: AI-assisted investment memo

Track 2, after [Project 8](../08_forensic_fraud_detector/); reuses `qfp.sec_data` (Projects 8) and `qfp.llm`. Set up on 2026-12-07; instructions to follow.

- Shared Claude helper: `src/qfp/llm.py` (`ask(system, payload, as_json=True)`)
- Data: SEC EDGAR (`qfp.sec_data`), prices (`qfp.data.fetch_prices`), 10-year Treasury (`qfp.data.fred_series("DGS10")`); raw downloads cached in `data/cache/` (not committed)
- Outputs: `outputs/` in this folder
