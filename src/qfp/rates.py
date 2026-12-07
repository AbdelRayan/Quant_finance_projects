"""Risk-free rate from FRED (free, no key): 10-year US Treasury yield, series DGS10.

``risk_free_rate()`` returns (rate as a fraction, date). If FRED cannot be reached it returns the
fallback below, so a run never silently uses a made-up number: the date says where it came from.
"""
from __future__ import annotations

from .data import fred_series

FALLBACK = {"DGS10": (0.0508, "2026-12-03 (hardcoded fallback from FRED; update before use)")}


def risk_free_rate(series: str = "DGS10", fallback: bool = True) -> tuple[float, str]:
    try:
        s = fred_series(series, refresh=True)
        return float(s.iloc[-1]) / 100, f"{s.index[-1]:%Y-%m-%d} (FRED {series})"
    except Exception:  # noqa: BLE001 - offline or blocked
        if fallback and series in FALLBACK:
            return FALLBACK[series]
        raise
