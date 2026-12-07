"""Risk-free rate from FRED (free, no key): 10-year US Treasury yield, series DGS10.

``risk_free_rate()`` returns (rate as a fraction, date). If FRED cannot be reached it returns the
fallback below, so a run never silently uses a made-up number: the date says where it came from.
"""
from __future__ import annotations

import io
from urllib.request import urlopen

import pandas as pd

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
FALLBACK = {"DGS10": (0.0415, "2026-12-04 (hardcoded fallback; update before use)")}


def fred_series(series: str = "DGS10", timeout: float = 20) -> pd.Series:
    """Daily FRED series in percent, missing days ('.') dropped."""
    with urlopen(FRED_CSV.format(series=series), timeout=timeout) as r:
        df = pd.read_csv(io.BytesIO(r.read()))
    df.columns = ["date", "value"]
    s = pd.to_numeric(df["value"], errors="coerce")
    s.index = pd.to_datetime(df["date"])
    return s.dropna()


def risk_free_rate(series: str = "DGS10", fallback: bool = True) -> tuple[float, str]:
    try:
        s = fred_series(series)
        return float(s.iloc[-1]) / 100, f"{s.index[-1]:%Y-%m-%d} (FRED {series})"
    except Exception:  # noqa: BLE001 - offline or blocked
        if fallback and series in FALLBACK:
            return FALLBACK[series]
        raise
