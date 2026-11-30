"""Tests for the earnings-call event study (Project 6 at scale)."""
import numpy as np
import pandas as pd
import pytest

from qfp import earnings_study as es

DAYS = pd.bdate_range("2024-01-01", periods=20)


def test_after_close_call_reacts_next_session_and_weekend_rolls_forward():
    assert es.reaction_day(pd.Timestamp("2024-01-03 17:00"), DAYS) == pd.Timestamp("2024-01-04")
    assert es.reaction_day(pd.Timestamp("2024-01-03 08:30"), DAYS) == pd.Timestamp("2024-01-03")
    assert es.reaction_day(pd.Timestamp("2024-01-05 16:30"), DAYS) == pd.Timestamp("2024-01-08")   # Friday after close


def test_event_returns_are_abnormal_and_measured_from_the_prior_close():
    p = pd.DataFrame({"X": 100.0, "SPY": 100.0}, index=DAYS)
    d0 = DAYS[5]
    p.loc[d0:, "X"] = [90, 95, 97, 99, 101] + [101] * (len(DAYS) - 10)   # drop, then recover
    p.loc[d0:, "SPY"] = 100.0
    r = es.event_returns(p, "X", "SPY", d0)
    assert r["ret_1d"] == pytest.approx(-0.10)
    assert r["car_5d"] == pytest.approx(0.01)
    assert r["drawdown_5d"] == pytest.approx(-0.10)
    p["SPY"] = p["X"]                               # stock moves with the market: nothing abnormal
    assert es.event_returns(p, "X", "SPY", d0) == {"ret_1d": 0.0, "car_5d": 0.0, "drawdown_5d": 0.0}


def test_ols_recovers_a_slope_and_noise_has_a_high_permutation_p():
    rng = np.random.default_rng(1)
    x = pd.Series(rng.normal(size=40), name="x")
    y = 2 * x + rng.normal(scale=0.1, size=40)
    r = es.ols(y, x.to_frame(), n_perm=500)
    assert r["coef"]["x"] == pytest.approx(2, abs=0.05) and r["r2"] > 0.99 and r["perm_p_r2"] < 0.01
    noise = es.ols(pd.Series(rng.normal(size=40)), x.to_frame(), n_perm=500)
    assert noise["perm_p_r2"] > 0.05
