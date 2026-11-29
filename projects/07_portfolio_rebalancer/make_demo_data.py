"""Build the synthetic demo inputs for Project 7 (no network needed).

    python projects/07_portfolio_rebalancer/make_demo_data.py

Writes
  data/prices.csv          3 years of daily closes (SYNTHETIC: real tickers, simulated prices)
  data/securities.csv      sector, asset class, liquidity (average daily volume) and factor scores
  portfolio.json           the client's holdings by tax lot, cash, and the policy benchmark

The prices come from a one-factor market model plus a technology shock, seeded, so every
run is identical. They are shaped so the portfolio has drifted the way real ones do: the
winners (tech, above all NVDA) grew far past their target weights. On a Mac with internet,
run.py --live swaps in real Yahoo Finance prices for the same tickers.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SEED = 73  # picked from a seed scan so the drift tells the usual story (tech winners overweight)
START, END = "2023-11-27", "2026-11-27"

# ticker: (name, asset_class, sector, beta, idio daily vol, extra annual drift, start price,
#          avg daily volume in shares, market cap $bn, value, growth, quality scores)
SECURITIES = {
    "AAPL": ("Apple", "Equity", "Technology", 1.10, .012, .02, 190, 55e6, 3500, -.8, .3, 1.5),
    "MSFT": ("Microsoft", "Equity", "Technology", 1.05, .011, .04, 375, 22e6, 3300, -.7, .8, 1.4),
    "NVDA": ("Nvidia", "Equity", "Technology", 1.80, .025, .10, 48, 250e6, 4000, -1.5, 2.0, 1.2),
    "AMZN": ("Amazon", "Equity", "Consumer Discretionary", 1.30, .016, .03, 145, 40e6, 2300, -.6, .9, .3),
    "GOOGL": ("Alphabet", "Equity", "Communication Services", 1.15, .015, .05, 135, 25e6, 2600, -.2, .7, 1.0),
    "JPM": ("JPMorgan Chase", "Equity", "Financials", 1.00, .011, .02, 155, 9e6, 700, .9, -.1, .4),
    "JNJ": ("Johnson & Johnson", "Equity", "Health Care", .50, .009, -.04, 155, 7e6, 380, .6, -.6, .8),
    "XOM": ("Exxon Mobil", "Equity", "Energy", .80, .014, -.08, 103, 15e6, 480, 1.2, -.9, .0),
    "PG": ("Procter & Gamble", "Equity", "Consumer Staples", .45, .008, -.01, 147, 7e6, 380, .2, -.5, .9),
    "ARDM": ("Ardent Motion Systems (fictional small cap)", "Equity", "Industrials", 1.30, .022, -.10, 42,
             1.5e4, 1.9, .8, .2, -1.2),
    "AGG": ("US aggregate bond ETF", "Bond ETF", "Bonds", .05, .003, .03, 95, 7e6, np.nan, 0, 0, 0),
    "GLD": ("Gold ETF", "Commodity ETF", "Commodities", .10, .009, .08, 185, 8e6, np.nan, 0, 0, 0),
}
TECH = {"AAPL": 1.0, "MSFT": 1.0, "NVDA": 1.6, "GOOGL": .5}
POLICY = {"AAPL": .08, "MSFT": .08, "NVDA": .06, "AMZN": .06, "GOOGL": .06, "JPM": .06, "JNJ": .06,
          "XOM": .05, "PG": .06, "ARDM": .03, "AGG": .30, "GLD": .07, "CASH": .03}


def simulate() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    dates = pd.bdate_range(START, END)
    n = len(dates)
    market = rng.normal(.0005, .011, n)
    tech = rng.normal(.0003, .006, n)
    out = {"SPY": 455 * np.cumprod(1 + market)}
    for t, (_, ac, _, beta, idio, alpha, p0, *_r) in SECURITIES.items():
        drift = alpha / 252 if ac == "Equity" else alpha / 252 - beta * .0005
        r = drift + beta * market + TECH.get(t, 0) * tech + rng.normal(0, idio, n)
        out[t] = p0 * np.cumprod(1 + r)
    return pd.DataFrame(out, index=dates).round(2)


def main():
    (HERE / "data").mkdir(exist_ok=True)
    prices = simulate()
    prices.index.name = "date"
    prices.to_csv(HERE / "data" / "prices.csv")

    sec = pd.DataFrame(
        [(t, *v[:3], v[7], v[8], v[9], v[10], v[11]) for t, v in SECURITIES.items()],
        columns=["ticker", "name", "asset_class", "sector", "adv_shares", "market_cap_bn",
                 "value_score", "growth_score", "quality_score"])
    sec.to_csv(HERE / "data" / "securities.csv", index=False)

    p0 = prices.iloc[0]
    lots = []
    for t, w in POLICY.items():
        if t != "CASH":
            lots.append({"ticker": t, "shares": int(1_000_000 * w // p0[t]), "cost_basis": float(p0[t]),
                         "purchase_date": START})
    # later top-ups: a short-term NVDA lot, a JNJ lot, and an XOM lot bought 18 days ago
    for t, d, usd in [("NVDA", "2026-03-16", 30_000), ("JNJ", "2026-07-01", 15_000), ("XOM", "2026-11-09", 20_000)]:
        px = float(prices.loc[d, t])
        lots.append({"ticker": t, "shares": int(usd // px), "cost_basis": px, "purchase_date": d})
    for i, lot in enumerate(lots, 1):
        lot["lot_id"] = f"L{i:02d}"
    portfolio = {
        "client": "Demo client (synthetic)",
        "as_of": END,
        "base_currency": "USD",
        "cash_usd": 25_000.0,
        "lots": lots,
        "benchmark_name": "Client policy portfolio (60% stocks / 30% bonds / 7% gold / 3% cash)",
        "benchmark_weights": POLICY,
        "market_index": "SPY",
        "data_source": "synthetic prices (seed %d), not real market data" % SEED,
    }
    (HERE / "portfolio.json").write_text(json.dumps(portfolio, indent=2) + "\n")
    last = prices.iloc[-1]
    val = {t: sum(l["shares"] for l in lots if l["ticker"] == t) * last[t] for t in SECURITIES}
    tot = sum(val.values()) + portfolio["cash_usd"]
    print(f"portfolio value {tot:,.0f}")
    for t, v in sorted(val.items(), key=lambda kv: -kv[1]):
        print(f"{t:6s} {v / tot:6.1%}  policy {POLICY[t]:.0%}  price {p0[t]:.0f} -> {last[t]:.0f}")


if __name__ == "__main__":
    main()
