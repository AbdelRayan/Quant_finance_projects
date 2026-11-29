"""Portfolio rebalancer: the maths behind Project 7.

Design rule: code does every number (weights, returns, risk, trades, taxes, checks); the LLM
only turns the client's sentence into a constraint spec and writes the explanation
(see ``rebalance_llm``). A proposal is built in five steps:

1. ``load_book``      holdings by tax lot + prices + security data
2. ``portfolio_state`` / ``market_data``   the two input JSONs the prompt asks for
3. ``solve``          convex optimiser: stay close to the benchmark, pay little cost and tax,
                      obey every constraint. Tax lots are decision variables, so it also
                      picks which lots to sell.
4. ``propose``        whole shares, trades, pre/post metrics, tax, compliance, execution
5. ``relax``          if the constraints cannot all hold, the smallest change to each one
                      that would make the problem solvable
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import cvxpy as cp
import numpy as np
import pandas as pd

TRADING_DAYS = 252
RISK_FREE = 0.04          # cash yield, annual
EQUITY_PREMIUM = 0.05     # CAPM: expected return = risk free + beta x premium
TAX_RATE_LONG = 0.20      # US federal rates, illustrative
TAX_RATE_SHORT = 0.37
WASH_SALE_DAYS = 30
COST_BPS = 10             # trading cost assumed per dollar traded (spread + impact)
RISK_AVERSION = 50.0      # weight on active variance in the objective
MIN_TRADE_USD = 1_000     # smaller trades are dropped as not worth the ticket
FACTORS = ["growth", "value", "momentum", "quality", "low_vol", "size"]

# The constraint spec the LLM fills from the client's words. Every key is optional.
SPEC_FIELDS = {
    "objective": "'track_benchmark' (default) or 'min_volatility'",
    "max_single_stock_weight": "cap on any one stock, e.g. 0.08 (ETFs and cash exempt)",
    "position_caps": "{ticker: max weight}",
    "position_floors": "{ticker: min weight}",
    "sector_caps": "{sector: max weight}",
    "sector_floors": "{sector: min weight}",
    "min_cash_weight": "e.g. 0.05",
    "max_cash_weight": "e.g. 0.10",
    "max_beta": "beta vs the market index, e.g. 0.8",
    "min_beta": "",
    "max_volatility": "annual, e.g. 0.12",
    "max_tracking_error": "annual vs benchmark, e.g. 0.03",
    "max_turnover": "one-way, (buys + sells) / 2 / portfolio value, e.g. 0.15",
    "max_realized_gain_usd": "net realised gain limit in dollars",
    "avoid_short_term_gains": "true = never sell a lot held under a year at a gain",
    "avoid_wash_sales": "true = never sell at a loss a ticker bought in the last 30 days",
    "no_sell": "[tickers]",
    "no_buy": "[tickers]",
    "sell_all": "[tickers]",
}
NUMERIC_MAX = ["max_single_stock_weight", "max_cash_weight", "max_beta", "max_volatility",
               "max_tracking_error", "max_turnover", "max_realized_gain_usd"]
NUMERIC_MIN = ["min_cash_weight", "min_beta"]


# ---------------------------------------------------------------- data
@dataclass
class Book:
    prices: pd.DataFrame          # daily closes, columns = tickers (+ market index)
    securities: pd.DataFrame      # index ticker: name, asset_class, sector, adv_shares, scores
    lots: pd.DataFrame            # lot_id, ticker, shares, cost_basis, purchase_date
    cash: float
    benchmark: pd.Series          # weights incl. CASH, sums to 1
    market_index: str = "SPY"
    meta: dict = field(default_factory=dict)

    @property
    def as_of(self) -> pd.Timestamp:
        return self.prices.index[-1]

    @property
    def tickers(self) -> list[str]:   # tradable universe, cash excluded
        return list(self.securities.index)

    @property
    def assets(self) -> list[str]:    # universe + cash, the order used in every vector
        return self.tickers + ["CASH"]

    @property
    def last(self) -> pd.Series:
        return self.prices.iloc[-1]


def load_book(portfolio_path, securities_path, prices: pd.DataFrame | str | Path) -> Book:
    pf = json.loads(Path(portfolio_path).read_text())
    sec = pd.read_csv(securities_path).set_index("ticker")
    if not isinstance(prices, pd.DataFrame):
        prices = pd.read_csv(prices, index_col=0, parse_dates=True)
    lots = pd.DataFrame(pf["lots"])
    lots["purchase_date"] = pd.to_datetime(lots["purchase_date"])
    bench = pd.Series(pf["benchmark_weights"], dtype=float).reindex(list(sec.index) + ["CASH"]).fillna(0)
    meta = {k: v for k, v in pf.items() if k not in ("lots", "benchmark_weights", "cash_usd")}
    return Book(prices.sort_index(), sec, lots, float(pf["cash_usd"]), bench / bench.sum(),
                pf.get("market_index", "SPY"), meta)


def shares_held(book: Book, lots: pd.DataFrame | None = None) -> pd.Series:
    lots = book.lots if lots is None else lots
    return lots.groupby("ticker")["shares"].sum().reindex(book.tickers).fillna(0)


def weights(book: Book, shares: pd.Series | None = None, cash: float | None = None) -> pd.Series:
    shares = shares_held(book) if shares is None else shares
    cash = book.cash if cash is None else cash
    val = pd.concat([shares * book.last[book.tickers], pd.Series({"CASH": cash})])
    return val / val.sum()


def portfolio_value(book: Book) -> float:
    return float((shares_held(book) * book.last[book.tickers]).sum() + book.cash)


# ---------------------------------------------------------------- risk model
@dataclass
class RiskModel:
    returns: pd.DataFrame   # daily simple returns, assets incl. CASH (constant risk-free)
    cov: pd.DataFrame       # annual covariance, 1y window, shrunk 10% to the diagonal
    beta: pd.Series         # vs market index, 1y OLS
    mu: pd.Series           # CAPM expected annual return
    bench_returns: pd.Series
    sqrt_cov: np.ndarray    # S with S.T @ S = cov, for second-order cone constraints


def risk_model(book: Book, window: int = TRADING_DAYS, shrink: float = 0.10) -> RiskModel:
    rets = book.prices[book.tickers + [book.market_index]].pct_change().dropna()
    rets["CASH"] = (1 + RISK_FREE) ** (1 / TRADING_DAYS) - 1
    recent = rets.iloc[-window:]
    cov = recent[book.assets].cov() * TRADING_DAYS
    cov.loc["CASH", :] = cov.loc[:, "CASH"] = 0.0
    cov = (1 - shrink) * cov + shrink * np.diag(np.diag(cov))
    cov = pd.DataFrame(cov, index=book.assets, columns=book.assets)
    m = recent[book.market_index]
    beta = recent[book.assets].apply(lambda r: np.cov(r, m)[0, 1] / m.var())
    beta["CASH"] = 0.0
    mu = RISK_FREE + beta * EQUITY_PREMIUM
    vals, vecs = np.linalg.eigh(cov.values)
    sqrt_cov = (vecs * np.sqrt(np.clip(vals, 0, None))).T
    bench = rets[book.assets] @ book.benchmark[book.assets]
    return RiskModel(rets[book.assets], cov, beta, mu, bench, sqrt_cov)


def factor_scores(book: Book) -> pd.DataFrame:
    """Z-scores per stock (0 for bonds, gold, cash). Momentum and low-vol come from prices;
    value, growth and quality are security-file scores; size is minus log market cap, so a
    positive size tilt means a lean towards smaller companies."""
    sec = book.securities
    eq = sec.index[sec["asset_class"] == "Equity"]
    p = book.prices[eq]
    raw = pd.DataFrame(index=eq)
    raw["momentum"] = p.iloc[-22] / p.iloc[-253] - 1                       # 12-1 month return
    raw["low_vol"] = -p.pct_change().iloc[-252:].std()
    raw["size"] = -np.log(sec.loc[eq, "market_cap_bn"])
    for f in ["value", "growth", "quality"]:
        raw[f] = sec.loc[eq, f"{f}_score"]
    z = (raw - raw.mean()) / raw.std(ddof=0)
    return z[FACTORS].reindex(book.assets).fillna(0.0)


# ---------------------------------------------------------------- metrics
def sector_weights(book: Book, w: pd.Series) -> pd.Series:
    sector = pd.concat([book.securities["sector"], pd.Series({"CASH": "Cash"})])
    return w.groupby(sector).sum()


def metrics(book: Book, rm: RiskModel, w: pd.Series) -> dict:
    w = w.reindex(book.assets).fillna(0)
    a = w - book.benchmark
    r = rm.returns @ w                                      # history replayed with today's weights
    er = float(rm.mu @ w)
    vol = float(np.sqrt(w @ rm.cov @ w))
    down = np.sqrt((np.minimum(r - RISK_FREE / TRADING_DAYS, 0) ** 2).mean() * TRADING_DAYS)
    equity = (1 + r).cumprod()
    top5 = w.drop("CASH").sort_values(ascending=False).head(5)
    return {
        "expected_return": er,
        "volatility": vol,
        "sharpe_ratio": (er - RISK_FREE) / vol,
        "sortino_ratio": (er - RISK_FREE) / down,
        "max_drawdown_estimate": float((equity / equity.cummax() - 1).min()),
        "tracking_error_vs_benchmark": float(np.sqrt(a @ rm.cov @ a)),
        "beta": float(rm.beta @ w),
        "concentration_risk": float(top5.sum()),
        "top5_holdings": list(top5.index),
    }


def risk_contributions(rm: RiskModel, w: pd.Series) -> pd.Series:
    """Share of portfolio variance each asset is responsible for (sums to 1)."""
    mrc = rm.cov @ w
    return w * mrc / (w @ mrc)


# ---------------------------------------------------------------- the two input JSONs
def portfolio_state(book: Book, rm: RiskModel) -> dict:
    w = weights(book)
    sh = shares_held(book)
    fs = factor_scores(book)
    pos = [{"ticker": t, "name": book.securities.loc[t, "name"], "sector": book.securities.loc[t, "sector"],
            "shares": int(sh[t]), "price": round(float(book.last[t]), 2),
            "market_value_usd": round(float(sh[t] * book.last[t]), 2), "weight": round(float(w[t]), 4),
            "benchmark_weight": round(float(book.benchmark[t]), 4)} for t in book.tickers if sh[t] > 0]
    return {
        "as_of": str(book.as_of.date()), "base_currency": "USD",
        "total_value_usd": round(portfolio_value(book), 2), "cash_usd": book.cash,
        "positions": pos,
        "tax_lots": [{**r, "purchase_date": str(r["purchase_date"].date())} for r in book.lots.to_dict("records")],
        "sector_exposures": _round(sector_weights(book, w).to_dict()),
        "benchmark_sector_exposures": _round(sector_weights(book, book.benchmark).to_dict()),
        "factor_exposures": _round((fs.T @ w).to_dict()),
        "risk_metrics": _round(metrics(book, rm, w)),
        "benchmark": book.meta.get("benchmark_name", "benchmark"),
        "data_source": book.meta.get("data_source", ""),
    }


def market_data(book: Book, rm: RiskModel, corr_window: int = 90) -> dict:
    corr = rm.returns[book.tickers].iloc[-corr_window:].corr().round(2)
    return {
        "as_of": str(book.as_of.date()),
        "prices": _round(book.last[book.tickers].to_dict(), 2),
        "betas_vs_" + book.market_index: _round(rm.beta[book.tickers].to_dict(), 2),
        "annual_volatility": _round((np.sqrt(np.diag(rm.cov)) * 1)[:-1].tolist(), 4, keys=book.tickers),
        "avg_daily_volume_shares": book.securities["adv_shares"].astype(int).to_dict(),
        "correlations_90d": corr.to_dict(),
        "expected_return_model": f"CAPM: {RISK_FREE:.0%} + beta x {EQUITY_PREMIUM:.0%}",
    }


def to_jsonable(o):
    """json.dumps default= hook for numpy and pandas values."""
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o.date())
    raise TypeError(type(o))


def _round(d, nd=4, keys=None):
    if keys is not None:
        d = dict(zip(keys, d))
    return {k: (round(float(v), nd) if isinstance(v, (int, float, np.floating)) else v) for k, v in d.items()}


# ---------------------------------------------------------------- optimiser
@dataclass
class Solution:
    status: str
    w: pd.Series | None = None
    lot_sell_usd: pd.Series | None = None   # by lot_id
    buy_usd: pd.Series | None = None        # by ticker
    slack: dict | None = None               # elastic solve: how much each constraint had to bend


def _lot_table(book: Book) -> pd.DataFrame:
    L = book.lots.copy()
    px = book.last[L["ticker"]].values
    L["value"] = L["shares"] * px
    L["gain_per_usd"] = 1 - L["cost_basis"] / px                 # realised gain per $ sold
    L["days_held"] = (book.as_of - L["purchase_date"]).dt.days
    L["short_term"] = L["days_held"] <= 365
    # Wash sale: a lot sold at a loss while the same ticker was bought (another lot) in the last 30 days.
    recent = L[L["days_held"] <= WASH_SALE_DAYS]
    L["wash_sale_risk"] = [bool(gl < 0 and ((recent["ticker"] == t) & (recent["lot_id"] != lid)).any())
                           for t, lid, gl in zip(L["ticker"], L["lot_id"], L["gain_per_usd"])]
    return L


# How far a relaxation of each kind of limit "costs", per unit: used to compare relaxing
# different constraints in the elastic (combined-relaxation) problem.
RELAX_SCALE = {"weight": 0.01, "beta": 0.05, "usd": 10_000, "sold": 0.01}
CLIENT_RULE_PENALTY = 3.0   # dropping a "do not sell" / "no short-term gains" rule counts 3x


def _constraints(book: Book, rm: RiskModel, spec: dict, L: pd.DataFrame, w_assets, w_cash, w, b, x, V):
    """Every user constraint as (key, expression, 'max'|'min', limit, unit)."""
    T, A, sec = book.tickers, book.assets, book.securities
    beta = rm.beta.reindex(A).values
    g = L["gain_per_usd"].values
    out = []
    sector_expr = lambda s: w_cash if s == "Cash" else cp.sum(w_assets[[i for i, t in enumerate(T) if sec.loc[t, "sector"] == s]])
    if spec.get("max_single_stock_weight") is not None:
        for i, t in enumerate(T):
            if sec.loc[t, "asset_class"] == "Equity":
                out.append(("max_single_stock_weight", w_assets[i], "max", spec["max_single_stock_weight"], "weight"))
    for t, v in (spec.get("position_caps") or {}).items():
        out.append((f"position_caps.{t}", w_assets[T.index(t)], "max", v, "weight"))
    for t, v in (spec.get("position_floors") or {}).items():
        out.append((f"position_floors.{t}", w_assets[T.index(t)], "min", v, "weight"))
    for s, v in (spec.get("sector_caps") or {}).items():
        out.append((f"sector_caps.{s}", sector_expr(s), "max", v, "weight"))
    for s, v in (spec.get("sector_floors") or {}).items():
        out.append((f"sector_floors.{s}", sector_expr(s), "min", v, "weight"))
    if spec.get("min_cash_weight") is not None:
        out.append(("min_cash_weight", w_cash, "min", spec["min_cash_weight"], "weight"))
    if spec.get("max_cash_weight") is not None:
        out.append(("max_cash_weight", w_cash, "max", spec["max_cash_weight"], "weight"))
    if spec.get("max_beta") is not None:
        out.append(("max_beta", beta @ w, "max", spec["max_beta"], "beta"))
    if spec.get("min_beta") is not None:
        out.append(("min_beta", beta @ w, "min", spec["min_beta"], "beta"))
    if spec.get("max_volatility") is not None:
        out.append(("max_volatility", cp.norm(rm.sqrt_cov @ w), "max", spec["max_volatility"], "weight"))
    if spec.get("max_tracking_error") is not None:
        out.append(("max_tracking_error", cp.norm(rm.sqrt_cov @ (w - book.benchmark[A].values)), "max",
                    spec["max_tracking_error"], "weight"))
    if spec.get("max_turnover") is not None:
        out.append(("max_turnover", (cp.sum(b) + cp.sum(x)) / 2, "max", spec["max_turnover"], "weight"))
    if spec.get("max_realized_gain_usd") is not None:
        out.append(("max_realized_gain_usd", V * (g @ x), "max", spec["max_realized_gain_usd"], "usd"))
    idx = lambda mask: np.where(mask)[0]
    if spec.get("avoid_short_term_gains"):
        for i in idx(L["short_term"] & (L["gain_per_usd"] > 0)):
            out.append(("avoid_short_term_gains", x[i], "max", 0.0, "sold"))
    if spec.get("avoid_wash_sales"):
        for i in idx(L["wash_sale_risk"]):
            out.append(("avoid_wash_sales", x[i], "max", 0.0, "sold"))
    for t in spec.get("no_sell") or []:
        for i in idx(L["ticker"] == t):
            out.append((f"no_sell.{t}", x[i], "max", 0.0, "sold"))
    for t in spec.get("no_buy") or []:
        out.append((f"no_buy.{t}", b[T.index(t)], "max", 0.0, "sold"))
    for t in spec.get("sell_all") or []:
        out.append((f"sell_all.{t}", w_assets[T.index(t)], "max", 0.0, "sold"))
    return out


def solve(book: Book, rm: RiskModel, spec: dict, margin: float = 0.0, elastic: bool = False,
          rule_penalty: float = CLIENT_RULE_PENALTY) -> Solution:
    """Convex rebalance. Variables are dollars bought per ticker and dollars sold per lot,
    as fractions of portfolio value.

    ``margin`` tightens every limit so whole-share rounding afterwards cannot push a
    binding constraint over the line. ``elastic=True`` lets every user constraint bend
    by a slack that is heavily penalised: the solution then shows the smallest combined
    relaxation that makes the request possible (``Solution.slack``)."""
    T, A = book.tickers, book.assets
    V = portfolio_value(book)
    L = _lot_table(book)
    w0 = weights(book).reindex(A).values
    n, m = len(T), len(L)
    M = np.zeros((n, m))
    M[[T.index(t) for t in L["ticker"]], np.arange(m)] = 1
    b, x = cp.Variable(n, nonneg=True), cp.Variable(m, nonneg=True)
    w_assets = w0[:n] + b - M @ x
    w_cash = w0[n] + cp.sum(x) - cp.sum(b)
    w = cp.hstack([w_assets, cp.reshape(w_cash, (1,), order="C")])
    lv, g = L["value"].values / V, L["gain_per_usd"].values

    cons = [x <= lv, w_assets >= 0, w_cash >= 0]
    user = _constraints(book, rm, spec, L, w_assets, w_cash, w, b, x, V)
    slack = cp.Variable(len(user), nonneg=True) if elastic and user else None
    penalty = 0
    for j, (key, expr, kind, lim, unit) in enumerate(user):
        pad = margin * (lim if unit == "usd" else 1) * (10 if unit == "usd" else 1)
        if unit == "sold":
            pad = 0.0
        s = slack[j] if slack is not None else 0
        cons.append(expr <= lim - pad + s if kind == "max" else expr >= lim + pad - s)
        if slack is not None:
            wgt = rule_penalty if unit == "sold" else 1.0
            penalty += wgt * slack[j] / RELAX_SCALE[unit]

    # Tax is charged on gains only. Crediting losses would make "sell at a loss and buy straight
    # back" look profitable, which is exactly the wash sale the tax rules disallow.
    tax = np.where(L["short_term"], TAX_RATE_SHORT, TAX_RATE_LONG) * np.clip(g, 0, None)
    cost = COST_BPS / 1e4 * (cp.sum(b) + cp.sum(x)) + tax @ x
    target = 0 if spec.get("objective") == "min_volatility" else book.benchmark[A].values
    risk = cp.sum_squares(rm.sqrt_cov @ (w - target))
    obj = 0.5 * RISK_AVERSION * risk + cost + (1e3 * penalty if slack is not None else 0)
    prob = cp.Problem(cp.Minimize(obj), cons)
    try:
        prob.solve(solver=cp.CLARABEL)
    except cp.SolverError:
        return Solution("solver_error")
    if prob.status not in ("optimal", "optimal_inaccurate"):
        return Solution(prob.status)
    wv = pd.Series(np.r_[w_assets.value, w_cash.value], index=A)
    sol = Solution("optimal", wv, pd.Series(np.clip(x.value, 0, None) * V, index=L["lot_id"]),
                   pd.Series(np.clip(b.value, 0, None) * V, index=T))
    if slack is not None:
        sl = {}
        for (key, expr, kind, lim, unit), sv in zip(user, slack.value):
            if sv > 1e-6 * (RELAX_SCALE[unit] * 100):
                sl[key] = sl.get(key, 0.0) + float(sv) if unit == "sold" else max(sl.get(key, 0.0), float(sv))
        sol.slack = sl
    return sol


# ---------------------------------------------------------------- whole shares and checks
def to_trades(book: Book, sol: Solution) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Round the optimiser's dollars to whole shares. Returns (lot sales, ticker trades)."""
    L = _lot_table(book).set_index("lot_id")
    px = book.last
    sold = (sol.lot_sell_usd / px[L["ticker"]].values).round().clip(0, L["shares"]).astype(int)
    sales = L.assign(shares_sold=sold)[sold > 0]
    bought = (sol.buy_usd / px[book.tickers]).round().astype(int)
    rows = []
    for t in book.tickers:
        mine = sales.index[sales["ticker"] == t]
        q = int(bought[t]) - int(sales.loc[mine, "shares_sold"].sum())
        if q >= 0 or abs(q * px[t]) < MIN_TRADE_USD:   # net buy or dust: no lot is sold
            sales = sales.drop(mine)
        else:                                           # net sell: undo excess, highest-gain lots first
            excess = int(sales.loc[mine, "shares_sold"].sum()) + q
            for lid in sales.loc[mine].sort_values("gain_per_usd", ascending=False).index:
                cut = min(excess, int(sales.loc[lid, "shares_sold"]))
                sales.loc[lid, "shares_sold"] -= cut
                excess -= cut
            sales = sales[sales["shares_sold"] > 0]
        if q and abs(q * px[t]) >= MIN_TRADE_USD:
            rows.append({"ticker": t, "action": "BUY" if q > 0 else "SELL", "share_count": abs(q),
                         "price": float(px[t]), "notional_usd": round(abs(q) * float(px[t]), 2)})
    trades = pd.DataFrame(rows, columns=["ticker", "action", "share_count", "price", "notional_usd"])
    return sales, trades


def post_holdings(book: Book, trades: pd.DataFrame) -> tuple[pd.Series, float]:
    sh = shares_held(book).copy()
    cash = book.cash
    for r in trades.itertuples():
        q = r.share_count if r.action == "BUY" else -r.share_count
        sh[r.ticker] += q
        cash -= q * r.price
    return sh, cash


def compliance(book: Book, rm: RiskModel, spec: dict, w_pre: pd.Series, w_post: pd.Series,
               sales: pd.DataFrame, trades: pd.DataFrame) -> list[dict]:
    """One row per user constraint: limit, value before and after, buffer, pass/fail."""
    sec = book.securities
    mp, mq = metrics(book, rm, w_pre), metrics(book, rm, w_post)
    sp, sq = sector_weights(book, w_pre), sector_weights(book, w_post)
    V = portfolio_value(book)
    traded = float(trades["notional_usd"].sum()) / 2 / V if len(trades) else 0.0
    gain = float((sales["shares_sold"] * book.last[sales["ticker"]].values * sales["gain_per_usd"]).sum()) \
        if len(sales) else 0.0
    rows = []

    def add(name, kind, limit, pre, post, unit="weight"):
        buf = (limit - post) if kind == "max" else (post - limit)
        rows.append({"constraint": name, "type": kind, "limit": limit, "pre": pre, "post": post,
                     "buffer": buf, "unit": unit, "satisfied": bool(buf >= -1e-9)})

    if spec.get("max_single_stock_weight") is not None:
        eq = sec.index[sec["asset_class"] == "Equity"]
        tp, tq = w_pre[eq].idxmax(), w_post[eq].idxmax()
        add(f"No single stock above {spec['max_single_stock_weight']:.0%} (largest after: {tq})", "max",
            spec["max_single_stock_weight"], float(w_pre[tp]), float(w_post[tq]))
    for t, v in (spec.get("position_caps") or {}).items():
        add(f"{t} at most {v:.0%}", "max", v, float(w_pre[t]), float(w_post[t]))
    for t, v in (spec.get("position_floors") or {}).items():
        add(f"{t} at least {v:.0%}", "min", v, float(w_pre[t]), float(w_post[t]))
    for s, v in (spec.get("sector_caps") or {}).items():
        add(f"{s} at most {v:.0%}", "max", v, float(sp.get(s, 0)), float(sq.get(s, 0)))
    for s, v in (spec.get("sector_floors") or {}).items():
        add(f"{s} at least {v:.0%}", "min", v, float(sp.get(s, 0)), float(sq.get(s, 0)))
    if spec.get("min_cash_weight") is not None:
        add(f"Cash at least {spec['min_cash_weight']:.0%}", "min", spec["min_cash_weight"],
            float(w_pre["CASH"]), float(w_post["CASH"]))
    if spec.get("max_cash_weight") is not None:
        add(f"Cash at most {spec['max_cash_weight']:.0%}", "max", spec["max_cash_weight"],
            float(w_pre["CASH"]), float(w_post["CASH"]))
    for k, lab, kind in [("max_beta", "Beta at most", "max"), ("min_beta", "Beta at least", "min")]:
        if spec.get(k) is not None:
            add(f"{lab} {spec[k]:.2f}", kind, spec[k], mp["beta"], mq["beta"], "beta")
    if spec.get("max_volatility") is not None:
        add(f"Volatility at most {spec['max_volatility']:.1%}", "max", spec["max_volatility"],
            mp["volatility"], mq["volatility"])
    if spec.get("max_tracking_error") is not None:
        add(f"Tracking error at most {spec['max_tracking_error']:.1%}", "max", spec["max_tracking_error"],
            mp["tracking_error_vs_benchmark"], mq["tracking_error_vs_benchmark"])
    if spec.get("max_turnover") is not None:
        add(f"Turnover at most {spec['max_turnover']:.0%}", "max", spec["max_turnover"], 0.0, traded)
    if spec.get("max_realized_gain_usd") is not None:
        add(f"Realised gains at most ${spec['max_realized_gain_usd']:,.0f}", "max",
            spec["max_realized_gain_usd"], 0.0, gain, "usd")
    for t in spec.get("no_sell") or []:
        n = int(trades.loc[(trades["ticker"] == t) & (trades["action"] == "SELL"), "share_count"].sum())
        add(f"Do not sell {t}", "max", 0, 0, n, "shares")
    for t in spec.get("no_buy") or []:
        n = int(trades.loc[(trades["ticker"] == t) & (trades["action"] == "BUY"), "share_count"].sum())
        add(f"Do not buy {t}", "max", 0, 0, n, "shares")
    for t in spec.get("sell_all") or []:
        add(f"Exit {t} completely", "max", 0, float(w_pre[t]), float(w_post[t]))
    if spec.get("avoid_short_term_gains"):
        st = sales[(sales["short_term"]) & (sales["gain_per_usd"] > 0)] if len(sales) else sales
        add("No short-term gains realised", "max", 0, 0, len(st), "lots")
    if spec.get("avoid_wash_sales"):
        ws = sales[sales["wash_sale_risk"]] if len(sales) else sales
        add("No wash-sale lots sold", "max", 0, 0, len(ws), "lots")
    return rows


def tax_impact(book: Book, sales: pd.DataFrame, trades: pd.DataFrame) -> dict:
    px = book.last
    lots = []
    for lot_id, r in sales.iterrows():
        proceeds = r.shares_sold * px[r.ticker]
        g = r.shares_sold * (px[r.ticker] - r.cost_basis)
        bought_now = ((trades["ticker"] == r.ticker) & (trades["action"] == "BUY")).any()
        wash = bool(g < 0 and (r.wash_sale_risk or bought_now))
        lots.append({"lot_id": lot_id, "ticker": r.ticker, "shares_sold": int(r.shares_sold),
                     "purchase_date": str(r.purchase_date.date()), "days_held": int(r.days_held),
                     "term": "short" if r.short_term else "long", "cost_basis": round(float(r.cost_basis), 2),
                     "proceeds_usd": round(float(proceeds), 2), "realized_gain_usd": round(float(g), 2),
                     "wash_sale_risk": wash})
    df = pd.DataFrame(lots)
    st = df.loc[df["term"] == "short", "realized_gain_usd"].sum() if len(df) else 0.0
    lt = df.loc[df["term"] == "long", "realized_gain_usd"].sum() if len(df) else 0.0
    est = max(st, 0) * TAX_RATE_SHORT + max(lt, 0) * TAX_RATE_LONG  # losses offset within term (simplified)
    return {
        "lots": lots,
        "short_term_gain_usd": round(float(st), 2), "long_term_gain_usd": round(float(lt), 2),
        "net_realized_gain_usd": round(float(st + lt), 2),
        "estimated_tax_usd": round(float(est), 2),
        "tax_rates_assumed": {"short_term": TAX_RATE_SHORT, "long_term": TAX_RATE_LONG},
        "wash_sale_flags": [l for l in lots if l["wash_sale_risk"]],
        "wash_sale_rule": f"A loss is disallowed if the same security is bought within {WASH_SALE_DAYS} days "
                          "before or after the sale. Do not repurchase flagged tickers before "
                          f"{(book.as_of + pd.Timedelta(days=WASH_SALE_DAYS + 1)).date()}.",
    }


def execution_notes(book: Book, trades: pd.DataFrame) -> dict:
    adv = book.securities["adv_shares"]
    rows = []
    order = trades.assign(sell_first=trades["action"] != "SELL").sort_values(["sell_first", "notional_usd"],
                                                                              ascending=[True, False])
    for step, r in enumerate(order.itertuples(), 1):
        pct = r.share_count / adv[r.ticker]
        if pct > 0.05:
            typ, days = "limit order worked over several days (at most 10% of daily volume a day)", \
                int(np.ceil(pct / 0.10))
        elif pct > 0.01:
            typ, days = "VWAP algorithm through the day", 1
        else:
            typ, days = "marketable limit order (limit a few cents through the quote)", 1
        short = "Marketable limit" if pct <= 0.01 else "VWAP through the day" if pct <= 0.05 \
            else f"Limit order, worked over ~{days} days"
        rows.append({"step": step, "ticker": r.ticker, "action": r.action, "share_count": int(r.share_count),
                     "percent_of_adv": float(pct), "liquidity_flag": "thin" if pct > 0.05 else "ok",
                     "order_type": typ, "order_short": short, "days_to_complete": max(days, 1)})
    return {
        "sequence": rows,
        "sequencing_rule": "Sells first, largest first, so their cash funds the buys; buys go in once "
                           "sells are filled. Thin names are worked slowly with limit orders.",
        "thinly_traded": [r["ticker"] for r in rows if r["liquidity_flag"] == "thin"],
    }


# ---------------------------------------------------------------- full proposal
def propose(book: Book, rm: RiskModel, spec: dict, request: str = "", margin: float = 0.002,
            _relaxing: bool = True) -> dict:
    """Everything the prompt asks for, computed. Text fields are left as templates for the LLM."""
    sol = solve(book, rm, spec, margin)
    if sol.status != "optimal":
        sol = solve(book, rm, spec, 0.0)   # maybe only the safety margin made it infeasible
    if sol.status != "optimal":
        return {"request": request, "constraint_spec": spec, "feasible": False,
                "constraint_relaxation_proposal": relax(book, rm, spec) if _relaxing else None}
    sales, trades = to_trades(book, sol)
    sh, cash = post_holdings(book, trades)
    w_pre, w_post = weights(book), weights(book, sh, cash)
    V = portfolio_value(book)
    trades = trades.assign(percent_of_portfolio_delta=[float(w_post[t] - w_pre[t]) for t in trades["ticker"]])
    fs = factor_scores(book)
    sp, sq, sb = (sector_weights(book, x) for x in (w_pre, w_post, book.benchmark))
    pre, post = metrics(book, rm, w_pre), metrics(book, rm, w_post)
    checks = compliance(book, rm, spec, w_pre, w_post, sales, trades)
    out = {
        "request": request, "constraint_spec": spec, "feasible": True,
        "portfolio_value_usd": round(V, 2),
        "proposed_trades": [{**r, "rationale": ""} for r in trades.to_dict("records")],
        "pre_post_metrics": {k: {"pre": pre[k], "post": post[k]} for k in pre if k != "top5_holdings"},
        "top5_holdings": {"pre": pre["top5_holdings"], "post": post["top5_holdings"]},
        "sector_exposures_pre_post": {
            s: {"pre": float(sp.get(s, 0)), "post": float(sq.get(s, 0)), "benchmark": float(sb.get(s, 0)),
                "delta_vs_benchmark_pre": float(sp.get(s, 0) - sb.get(s, 0)),
                "delta_vs_benchmark_post": float(sq.get(s, 0) - sb.get(s, 0))}
            for s in sb.index.union(sp.index)},
        "factor_exposures": {
            f: {"pre": float(fs[f] @ w_pre), "post": float(fs[f] @ w_post), "benchmark": float(fs[f] @ book.benchmark),
                "tilt_pre": float(fs[f] @ (w_pre - book.benchmark)), "tilt_post": float(fs[f] @ (w_post - book.benchmark))}
            for f in FACTORS},
        "tax_impact_estimate": tax_impact(book, sales, trades),
        "constraint_compliance_check": checks,
        "all_constraints_satisfied": all(c["satisfied"] for c in checks),
        "execution_notes": execution_notes(book, trades),
        "weights": {"pre": w_pre.to_dict(), "post": w_post.to_dict(), "benchmark": book.benchmark.to_dict()},
        "one_paragraph_rationale": "",
    }
    reasons = trade_reasons(book, spec, out)
    for t in out["proposed_trades"]:
        t["reason_tags"] = reasons[t["ticker"]]
        t["rationale"] = template_rationale(book, t, out)
    out["one_paragraph_rationale"] = template_paragraph(book, out)
    return out


def trade_reasons(book: Book, spec: dict, out: dict) -> dict:
    """Why each trade happens, as tags the LLM can turn into a sentence."""
    w = out["weights"]
    sec = book.securities
    tags = {}
    for t in out["proposed_trades"]:
        tk, s = t["ticker"], sec.loc[t["ticker"], "sector"]
        r = []
        cap = spec.get("max_single_stock_weight")
        if t["action"] == "SELL":
            if cap is not None and sec.loc[tk, "asset_class"] == "Equity" and w["pre"][tk] > cap:
                r.append(f"above the {cap:.0%} single-stock cap")
            if s in (spec.get("sector_caps") or {}):
                r.append(f"{s} sector cap {spec['sector_caps'][s]:.0%}")
            if tk in (spec.get("sell_all") or []):
                r.append("client asked to exit")
            if w["pre"][tk] > w["benchmark"][tk]:
                r.append(f"overweight vs {w['benchmark'][tk]:.1%} benchmark")
            if spec.get("max_beta") is not None and book.securities.loc[tk, "asset_class"] == "Equity":
                r.append("lowers beta")
        else:
            if w["pre"][tk] < w["benchmark"][tk]:
                r.append(f"underweight vs {w['benchmark'][tk]:.1%} benchmark")
            if s in ("Bonds", "Commodities"):
                r.append("diversifier, low correlation with stocks")
        tags[tk] = r or ["moves the portfolio closer to the benchmark"]
    return tags


def template_rationale(book: Book, t: dict, out: dict) -> str:
    w = out["weights"]
    name = book.securities.loc[t["ticker"], "name"]
    verb = ("Sell all of" if w["post"][t["ticker"]] < 1e-9 else "Trim") if t["action"] == "SELL" else "Add to"
    if verb == "Sell all of":
        return f"Sell all of {name} ({w['pre'][t['ticker']]:.1%} of the portfolio; {'; '.join(t['reason_tags'])})."
    return (f"{verb} {name} from {w['pre'][t['ticker']]:.1%} to {w['post'][t['ticker']]:.1%} of the portfolio "
            f"({'; '.join(t['reason_tags'])}).")


def template_paragraph(book: Book, out: dict) -> str:
    m, tx = out["pre_post_metrics"], out["tax_impact_estimate"]
    sells = sum(t["notional_usd"] for t in out["proposed_trades"] if t["action"] == "SELL")
    buys = sum(t["notional_usd"] for t in out["proposed_trades"] if t["action"] == "BUY")
    return (f"We propose selling ${sells:,.0f} and buying ${buys:,.0f} across {len(out['proposed_trades'])} trades. "
            f"Volatility moves from {m['volatility']['pre']:.1%} to {m['volatility']['post']:.1%}, beta from "
            f"{m['beta']['pre']:.2f} to {m['beta']['post']:.2f}, and the top five holdings from "
            f"{m['concentration_risk']['pre']:.0%} to {m['concentration_risk']['post']:.0%} of the portfolio. "
            f"Net realised gains are ${tx['net_realized_gain_usd']:,.0f} (estimated tax ${tx['estimated_tax_usd']:,.0f}). "
            f"Every constraint you set is met.")


# ---------------------------------------------------------------- infeasible: what to relax
NICE_STEP = {"max_realized_gain_usd": 5_000, "max_beta": 0.01, "min_beta": 0.01}


def _nice(key: str, v: float, up: bool) -> float:
    step = NICE_STEP.get(key.split(".")[0], 0.005)
    q = np.ceil(v / step - 1e-9) if up else np.floor(v / step + 1e-9)
    return round(float(q * step), 4)


def _set(spec: dict, key: str, v):
    s = json.loads(json.dumps(spec))
    if key.startswith(("no_sell.", "sell_all.", "no_buy.")):
        grp, t = key.split(".", 1)
        s[grp] = [x for x in s[grp] if x != t]
    elif "." in key:
        grp, nm = key.split(".", 1)
        s[grp][nm] = v
    else:
        s[key] = v
    return s


def _describe(key: str, old, new) -> str:
    name = {"max_single_stock_weight": "single-stock cap", "max_beta": "beta limit", "min_beta": "beta floor",
            "max_volatility": "volatility limit", "max_tracking_error": "tracking-error limit",
            "max_turnover": "turnover limit", "max_realized_gain_usd": "realised-gain limit",
            "min_cash_weight": "cash floor", "max_cash_weight": "cash cap"}
    if key.startswith(("no_sell.", "sell_all.", "no_buy.")):
        grp, t = key.split(".", 1)
        return {"no_sell": f"allow selling some {t}", "sell_all": f"keep some {t}",
                "no_buy": f"allow buying {t}"}[grp]
    if key in ("avoid_short_term_gains", "avoid_wash_sales"):
        return "allow " + ("short-term gains" if key == "avoid_short_term_gains" else "wash-sale lots")
    fmt = (lambda v: f"${v:,.0f}") if key == "max_realized_gain_usd" else \
        (lambda v: f"{v:.2f}") if "beta" in key else (lambda v: f"{v:.1%}")
    label = name.get(key, key.replace("_", " ").replace(".", " "))
    return f"{label} from {fmt(old)} to {fmt(new)}"


def _summary(p: dict) -> dict:
    V = p["portfolio_value_usd"]
    return {"turnover": sum(t["notional_usd"] for t in p["proposed_trades"]) / 2 / V,
            "net_realized_gain_usd": p["tax_impact_estimate"]["net_realized_gain_usd"],
            "volatility_post": p["pre_post_metrics"]["volatility"]["post"],
            "beta_post": p["pre_post_metrics"]["beta"]["post"],
            "n_trades": len(p["proposed_trades"]),
            "all_constraints_satisfied": p["all_constraints_satisfied"]}


def _combined(book: Book, rm: RiskModel, spec: dict, rules: list, rule_penalty: float) -> dict | None:
    sol = solve(book, rm, spec, elastic=True, rule_penalty=rule_penalty)
    if sol.status != "optimal":
        return None
    changes = []
    for k, sv in (sol.slack or {}).items():
        grp = k.split(".")[0]
        if k in rules or grp in ("no_sell", "sell_all", "no_buy"):
            changes.append({"constraint": k, "from": True, "to": False})
            continue
        cur = spec[grp][k.split(".")[1]] if "." in k else spec[k]
        up = not (grp in NUMERIC_MIN or grp.endswith("floors"))
        changes.append({"constraint": k, "from": cur, "to": _nice(k, cur + sv if up else cur - sv, up)})
    rel = sum(CLIENT_RULE_PENALTY if isinstance(c["to"], bool) else abs(c["to"] - c["from"]) / max(abs(c["from"]), .01)
              for c in changes)
    return {"kind": "combined", "changes": changes, "description": "", "relative_change": float(rel)}


def relax(book: Book, rm: RiskModel, spec: dict, tol: float = 0.001) -> dict:
    """What to change when no trade list meets every constraint.

    1. Single fixes: for each numeric limit alone, bisection finds the smallest change that
       makes the problem solvable (rounded to a client-friendly number); for each rule
       (do-not-sell, no short-term gains) whether dropping it alone is enough.
    2. Combined fix: an elastic version of the problem lets every constraint bend at a
       penalty and finds the smallest joint change. Used when no single fix exists."""
    feasible = lambda s: solve(book, rm, s).status == "optimal"
    loose = {"max_single_stock_weight": 1.0, "max_cash_weight": 1.0, "max_beta": 3.0, "max_volatility": 1.0,
             "max_tracking_error": 1.0, "max_turnover": 1.0, "max_realized_gain_usd": 1e8,
             "min_cash_weight": 0.0, "min_beta": -1.0}
    keys = [k for k in NUMERIC_MAX + NUMERIC_MIN if spec.get(k) is not None]
    keys += [f"{g}.{n}" for g in ["sector_caps", "position_caps", "sector_floors", "position_floors"]
             for n in (spec.get(g) or {})]
    opts = []
    for k in keys:
        grp = k.split(".")[0]
        cur = spec[grp][k.split(".")[1]] if "." in k else spec[k]
        up = not (grp in NUMERIC_MIN or grp.endswith("floors"))
        far = loose.get(grp, 1.0 if up else 0.0)
        if not feasible(_set(spec, k, far)):
            continue
        lo, hi = cur, far                      # lo infeasible, hi feasible
        scale = 1e5 if grp == "max_realized_gain_usd" else 1.0
        while abs(hi - lo) > tol * scale:
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if feasible(_set(spec, k, mid)) else (mid, hi)
        new = _nice(k, hi, up)
        opts.append({"kind": "single", "changes": [{"constraint": k, "from": cur, "to": new}],
                     "description": _describe(k, cur, new),
                     "relative_change": abs(new - cur) / max(abs(cur), RELAX_SCALE["weight"])})
    rules = [f"no_sell.{t}" for t in spec.get("no_sell") or []] + \
            [f"sell_all.{t}" for t in spec.get("sell_all") or []] + \
            [k for k in ("avoid_short_term_gains", "avoid_wash_sales") if spec.get(k)]
    for k in rules:
        s = _set(spec, k, False)
        if feasible(s):
            opts.append({"kind": "single", "changes": [{"constraint": k, "from": True, "to": False}],
                         "description": _describe(k, True, False), "relative_change": CLIENT_RULE_PENALTY})
    if not opts:
        # Nothing single works: ask the elastic problem for the smallest joint change, twice.
        # "keep your rules": do-not-sell style rules are expensive to bend, limits move instead.
        # "keep your limits": rules are cheap to bend, so the numeric limits stay put.
        for pen in [10 * CLIENT_RULE_PENALTY, 0.05]:
            o = _combined(book, rm, spec, rules, pen)
            if o and all(o["changes"] != p["changes"] for p in opts):
                dropped = [c["constraint"] for c in o["changes"] if isinstance(c["to"], bool)]
                o["label"] = ("Keep every rule, loosen the limits" if not dropped else
                              "Drop a rule (" + ", ".join(_describe(d, True, False) for d in dropped)
                              + ") so the limits move less")
                opts.append(o)
    for o in opts:
        for _ in range(4):   # nudge by one rounding step until whole-share trades pass every check
            s = spec
            for c in o["changes"]:
                s = _set(s, c["constraint"], c["to"])
            p = propose(book, rm, s, _relaxing=False)
            if p["feasible"] and p["all_constraints_satisfied"]:
                break
            for c in o["changes"]:
                if not isinstance(c["to"], bool):
                    grp = c["constraint"].split(".")[0]
                    up = not (grp in NUMERIC_MIN or grp.endswith("floors"))
                    step = NICE_STEP.get(grp, 0.005)
                    c["to"] = round(c["to"] + (step if up else -step), 4)
        o["description"] = "; ".join(_describe(c["constraint"], c["from"], c["to"]) for c in o["changes"])
        o["relaxed_spec"] = s
        o["result_if_relaxed"] = _summary(p) if p["feasible"] else None
    opts.sort(key=lambda o: o["relative_change"])
    return {"status": "infeasible",
            "explanation": "No set of trades meets every constraint at once. Each option changes as little as "
                           "possible; everything not listed stays as the client stated it.",
            "options": opts, "recommended": 0 if opts else None}
