"""Event study for earnings calls: do call signals explain the stock's reaction?

* ``reaction_day``: the first trading session that can react to the call (calls after the
  close or on a non-trading day move the next session).
* ``event_returns``: abnormal (stock minus benchmark) returns from the close before the reaction
  day: 1-day, 5-day cumulative, and the 5-day drawdown (the lowest point of the cumulative
  abnormal return over days 0..4, 0 if it never goes below the start).
* ``ols``: least squares with heteroskedasticity-robust (HC1) standard errors, and a
  permutation p-value for R² that does not rely on normal errors (40 calls is a small sample).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

MARKET_CLOSE_HOUR = 16   # US Eastern; the dataset's timestamps are local exchange time


def reaction_day(call_time: pd.Timestamp, trading_days: pd.DatetimeIndex) -> pd.Timestamp:
    """First session whose close reflects the call."""
    day = call_time.normalize()
    if call_time.hour >= MARKET_CLOSE_HOUR:
        day += pd.Timedelta(days=1)
    i = trading_days.searchsorted(day)
    if i >= len(trading_days):
        raise ValueError(f"no trading day on or after {day.date()}")
    return trading_days[i]


def event_returns(prices: pd.DataFrame, ticker: str, bench: str, day0: pd.Timestamp, n: int = 5) -> dict:
    """Abnormal returns over sessions day0 .. day0+n-1, measured from the close before day0."""
    idx = prices.index.get_loc(day0)
    if idx == 0 or idx + n > len(prices):
        raise ValueError(f"{ticker}: not enough prices around {day0.date()}")
    win = prices.iloc[idx - 1: idx + n]
    gross = win / win.iloc[0]                          # growth of 1 from the pre-event close
    car = (gross[ticker] - gross[bench]).iloc[1:]      # cumulative abnormal return, days 0..n-1
    return {"ret_1d": float(car.iloc[0]), f"car_{n}d": float(car.iloc[-1]),
            f"drawdown_{n}d": float(min(0.0, car.min()))}


def ols(y: pd.Series, X: pd.DataFrame, n_perm: int = 10_000, seed: int = 0) -> dict:
    """OLS with an intercept, HC1 robust t-stats, and a permutation p-value for R²."""
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    yv, Xv = d["y"].to_numpy(float), np.column_stack([np.ones(len(d)), d[X.columns].to_numpy(float)])
    n, k = Xv.shape
    xtx_inv = np.linalg.inv(Xv.T @ Xv)
    beta = xtx_inv @ Xv.T @ yv
    resid = yv - Xv @ beta
    r2 = 1 - resid @ resid / ((yv - yv.mean()) @ (yv - yv.mean()))
    meat = Xv.T @ (Xv * (resid ** 2)[:, None])
    se = np.sqrt(np.diag(xtx_inv @ meat @ xtx_inv) * n / (n - k))   # HC1
    t = beta / se
    p = 2 * stats.t.sf(np.abs(t), df=n - k)
    rng = np.random.default_rng(seed)
    proj = Xv @ xtx_inv @ Xv.T                                       # hat matrix: fitted = proj @ y
    tss = lambda v: (v - v.mean()) @ (v - v.mean())
    perm = np.array([(lambda v: 1 - (v - proj @ v) @ (v - proj @ v) / tss(v))(rng.permutation(yv))
                     for _ in range(n_perm)])
    names = ["const", *X.columns]
    return {"n": n, "r2": float(r2), "adj_r2": float(1 - (1 - r2) * (n - 1) / (n - k)),
            "perm_p_r2": float((1 + (perm >= r2).sum()) / (1 + n_perm)),
            "coef": dict(zip(names, beta.round(6))), "t": dict(zip(names, t.round(3))),
            "p": dict(zip(names, p.round(4)))}
