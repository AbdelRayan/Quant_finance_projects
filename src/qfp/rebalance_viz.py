"""Figures for the rebalancer: one per output field of the prompt, fully labelled.

``all_figures(book, rm, proposal, folder)`` writes every figure that applies to a proposal
(feasible: 10 figures; infeasible: drift, correlations, risk and the relaxation chart).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from . import rebalance as rb

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
PRE, POST, BENCH = "#a9b0bb", "#257de0", "#191919"
BUY, SELL = "#257de0", "#f47230"
OK, BAD = "#008a17", "#ec4647"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.titlesize": 12.5, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "figure.dpi": 110, "savefig.dpi": 160,
                     "savefig.bbox": "tight", "text.parse_math": False})
pct = lambda v, d=1: f"{v * 100:.{d}f}%"
usdk = lambda v, d=0: f"{'-' if v < 0 else ''}${abs(v) / 1e3:,.{d}f}k"


def _clean(ax, grid="x"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=.8)
        ax.set_axisbelow(True)


def _sub(ax, text, y=1.02):
    ax.text(0, y, text, transform=ax.transAxes, color=INK2, fontsize=9.5, va="bottom")


def _title(fig, ax, title, sub):
    ax.set_title(title, pad=30 if sub else 8)
    if sub:
        _sub(ax, sub)


def _names(book, tickers):
    return [f"{t}" for t in tickers]


# ------------------------------------------------------------- inputs
def drift(book, w_pre, title="Where the portfolio has drifted"):
    """Current weight vs benchmark (policy) weight per holding."""
    w = w_pre.drop("CASH").sort_values()
    b = book.benchmark[w.index]
    fig, ax = plt.subplots(figsize=(7.6, 5.2))
    y = np.arange(len(w))
    for i, t in enumerate(w.index):
        over = w[t] > b[t]
        ax.plot([b[t], w[t]], [i, i], color=SELL if over else BUY, lw=2.2, alpha=.9, zorder=1)
    ax.scatter(b, y, s=60, facecolor="white", edgecolor=BENCH, lw=1.6, zorder=3, label="Benchmark (policy) weight")
    ax.scatter(w, y, s=60, color=INK, zorder=4, label="Weight today")
    for i, t in enumerate(w.index):
        d = w[t] - b[t]
        ax.text(max(w[t], b[t]) + .006, i, f"{'+' if d > 0 else ''}{d * 100:.1f} pts", va="center", fontsize=8.5,
                color=INK2)
    ax.set_yticks(y, w.index)
    ax.xaxis.set_major_formatter(lambda v, _: pct(v, 0))
    ax.set_xlabel("Share of portfolio value")
    ax.set_xlim(0, max(w.max(), b.max()) * 1.18)
    _clean(ax)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    _title(fig, ax, title, "Orange line: the holding grew above its target. Blue line: it shrank below it.")
    return fig


def correlations(book, rm, window=90):
    c = rm.returns[book.tickers].iloc[-window:].corr()
    cmap = LinearSegmentedColormap.from_list("div", ["#257de0", "#f4f4f4", "#ec4647"])
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    im = ax.imshow(c.values, cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(len(c)), c.columns, rotation=60, ha="right")
    ax.set_yticks(range(len(c)), c.index)
    for i in range(len(c)):
        for j in range(len(c)):
            ax.text(j, i, f"{c.values[i, j]:.2f}".replace("0.", ".").replace("1.00", "1"), ha="center",
                    va="center", fontsize=7, color=INK if abs(c.values[i, j]) < .7 else "white")
    ax.spines[:].set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=.04, pad=.02)
    cb.set_label("Correlation of daily returns")
    _title(fig, ax, f"How the holdings move together ({window} trading days)",
           "Red: move together (no diversification). White: unrelated. Blue: move opposite (a hedge).")
    return fig


def risk_vs_money(book, rm, w_pre, w_post=None):
    """Share of money vs share of risk, the clearest picture of 'drifted and risky'."""
    rows = [("Today", w_pre)] + ([("After", w_post)] if w_post is not None else [])
    fig, axes = plt.subplots(1, len(rows), figsize=(5.2 * len(rows), 5), sharey=True, squeeze=False)
    order = rb.risk_contributions(rm, w_pre).drop("CASH").sort_values().index
    for ax, (lab, w) in zip(axes[0], rows):
        rc = rb.risk_contributions(rm, w).drop("CASH")[order]
        y = np.arange(len(order))
        ax.barh(y + .2, w[order], height=.38, color=PRE, label="Share of money")
        ax.barh(y - .2, rc, height=.38, color=SELL, label="Share of risk")
        ax.set_yticks(y, order)
        ax.xaxis.set_major_formatter(lambda v, _: pct(v, 0))
        ax.set_xlabel("Share of portfolio")
        ax.set_title(lab, loc="left", fontsize=11)
        _clean(ax)
    axes[0][0].legend(frameon=False, loc="lower right", fontsize=9)
    fig.suptitle("Money vs risk: who drives the ups and downs", x=.01, ha="left", fontweight="bold", y=1.1)
    fig.text(.01, 1.03, "Share of risk = how much of the portfolio's variance comes from that holding "
             "(it counts both its own swings and how it moves with the rest).", color=INK2, fontsize=9.5)
    return fig


# ------------------------------------------------------------- output fields
def trades_chart(book, prop):
    t = pd.DataFrame(prop["proposed_trades"])
    t["signed"] = np.where(t["action"] == "BUY", 1, -1) * t["notional_usd"]
    t = t.sort_values("signed")
    fig, ax = plt.subplots(figsize=(8, .45 * len(t) + 1.8))
    y = np.arange(len(t))
    ax.barh(y, t["signed"], color=np.where(t["signed"] > 0, BUY, SELL), height=.62)
    for i, r in enumerate(t.itertuples()):
        lab = f"{r.action} {r.share_count:,} sh  ${r.notional_usd / 1e3:,.0f}k  ({r.percent_of_portfolio_delta * 100:+.1f} pts)"
        ax.text(r.signed + (6e3 if r.signed > 0 else -6e3), i, lab, va="center",
                ha="left" if r.signed > 0 else "right", fontsize=8.5, color=INK)
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks(y, t["ticker"])
    lim = t["signed"].abs().max() * 2.3
    ax.set_xlim(-lim, lim)
    ax.xaxis.set_major_formatter(lambda v, _: usdk(abs(v)))
    ax.set_xlabel("Dollars traded (sells left, buys right)")
    _clean(ax)
    sells, buys = -t.loc[t.signed < 0, "signed"].sum(), t.loc[t.signed > 0, "signed"].sum()
    _title(fig, ax, "proposed_trades: what to sell and what to buy",
           f"Sells ${sells / 1e3:,.0f}k, buys ${buys / 1e3:,.0f}k; the ${(sells - buys) / 1e3:,.0f}k difference stays as cash. "
           "pts = change in the holding's share of the portfolio.")
    return fig


METRIC_INFO = {
    "expected_return": ("Expected return", "higher", pct, "CAPM guess: 4% + beta x 5%"),
    "volatility": ("Volatility", "lower", pct, "typical yearly swing"),
    "sharpe_ratio": ("Sharpe ratio", "higher", lambda v: f"{v:.2f}", "return above cash per unit of risk"),
    "sortino_ratio": ("Sortino ratio", "higher", lambda v: f"{v:.2f}", "like Sharpe, counts only down days"),
    "max_drawdown_estimate": ("Max drawdown (3y replay)", "higher", pct, "worst peak-to-trough fall"),
    "tracking_error_vs_benchmark": ("Tracking error", "lower", pct, "yearly gap vs the benchmark"),
    "beta": ("Beta vs stock market", "lower", lambda v: f"{v:.2f}", "1.0 = moves like the market"),
    "concentration_risk": ("Top-5 holdings", "lower", lambda v: pct(v, 0), "share in the five largest"),
}


def metrics_chart(prop, limits=None):
    m = prop["pre_post_metrics"]
    limits = limits or {}
    fig, axes = plt.subplots(2, 4, figsize=(12, 5.4))
    for ax, (k, (name, better, fmt, note)) in zip(axes.flat, METRIC_INFO.items()):
        pre, post = m[k]["pre"], m[k]["post"]
        improved = (post > pre) if better == "higher" else (post < pre)
        ax.bar([0, 1], [pre, post], color=[PRE, POST], width=.6)
        for x, v in [(0, pre), (1, post)]:
            ax.text(x, v, fmt(v), ha="center", va="bottom" if v >= 0 else "top", fontsize=10, color=INK,
                    fontweight="bold" if x else "normal")
        if k in limits:
            ax.axhline(limits[k], color=INK, ls="--", lw=1)
            ax.text(1.42, limits[k], "your limit", fontsize=7.5, color=INK2, va="bottom", ha="right")
        ax.set_xticks([0, 1], ["Before", "After"])
        ax.set_yticks([])
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.axhline(0, color=GRID, lw=1)
        lo, hi = min(0, pre, post), max(0, pre, post, limits.get(k, 0))
        ax.set_ylim(lo * 1.3 if lo < 0 else 0, hi * 1.3 if hi > 0 else .01)
        ax.set_title(name, fontsize=10.5, loc="left")
        ax.text(0, -.2, f"{better} is better: {'improved' if improved else 'worse'}\n{note}", transform=ax.transAxes,
                fontsize=8, color=OK if improved else BAD, va="top")
    fig.suptitle("pre_post_metrics: the portfolio's risk report before and after the trades", x=.01, ha="left",
                 fontweight="bold", y=1.03)
    fig.text(.01, .975, "Grey = today, blue = after. Volatility, beta, tracking error and top-5 come from the risk "
             "model; drawdown and Sortino replay the last 3 years with the new weights.", color=INK2, fontsize=9.5)
    fig.subplots_adjust(hspace=.85, wspace=.25)
    return fig


def sectors_chart(prop, caps=None):
    s = pd.DataFrame(prop["sector_exposures_pre_post"]).T.sort_values("benchmark")
    caps = caps or {}
    fig, ax = plt.subplots(figsize=(8.4, 5.6))
    y = np.arange(len(s))
    ax.barh(y + .19, s["pre"], height=.36, color=PRE, label="Before")
    ax.barh(y - .19, s["post"], height=.36, color=POST, label="After")
    for i, (sec, r) in enumerate(s.iterrows()):
        ax.plot([r.benchmark] * 2, [i - .45, i + .45], color=BENCH, lw=2.2, zorder=4)
        ax.text(max(r.pre, r.post, r.benchmark) + .008, i,
                f"vs benchmark: {r.delta_vs_benchmark_pre * 100:+.1f} -> {r.delta_vs_benchmark_post * 100:+.1f} pts",
                va="center", fontsize=8, color=INK2)
        if sec in caps:
            ax.plot([caps[sec]] * 2, [i - .5, i + .5], color=SELL, lw=1.6, ls="--", zorder=5)
    ax.plot([], [], color=BENCH, lw=2.2, label="Benchmark")
    if caps:
        ax.plot([], [], color=SELL, lw=1.6, ls="--", label="Your cap")
    ax.set_yticks(y, s.index)
    ax.xaxis.set_major_formatter(lambda v, _: pct(v, 0))
    ax.set_xlim(0, s[["pre", "post", "benchmark"]].values.max() * 1.55)
    ax.set_xlabel("Share of portfolio value")
    _clean(ax)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    _title(fig, ax, "sector_exposures_pre_post: where the money sits, by industry",
           "Black tick = the benchmark. pts = percentage points above (+) or below (-) the benchmark.")
    return fig


FACTOR_INFO = {"growth": "fast-growing sales/earnings", "value": "cheap vs book value", "momentum": "rose over the last year",
               "quality": "high, stable profits", "low_vol": "calm share prices", "size": "smaller companies"}


def factors_chart(prop):
    f = pd.DataFrame(prop["factor_exposures"]).T
    fig, ax = plt.subplots(figsize=(8, 4.6))
    y = np.arange(len(f))[::-1]
    for yi, (k, r) in zip(y, f.iterrows()):
        ax.annotate("", xy=(r.tilt_post, yi), xytext=(r.tilt_pre, yi),
                    arrowprops=dict(arrowstyle="-|>", color=POST, lw=1.8, shrinkA=4, shrinkB=2))
        ax.scatter(r.tilt_pre, yi, s=55, color=PRE, zorder=3)
        ax.scatter(r.tilt_post, yi, s=55, color=POST, zorder=4)
        ax.text(1.01, yi, f"{r.tilt_pre:+.2f} -> {r.tilt_post:+.2f}", va="center", fontsize=8.5, color=INK2,
                transform=ax.get_yaxis_transform())
    ax.axvline(0, color=BENCH, lw=1.2)
    ax.set_yticks(y, [f"{k.replace('_', '-')}\n({FACTOR_INFO[k]})" for k in f.index], fontsize=8.5)
    m = max(f[["tilt_pre", "tilt_post"]].abs().values.max() * 1.6, .2)
    ax.set_xlim(-m, m)
    ax.set_xlabel("Tilt vs benchmark (weighted z-score; 0 = same style as the benchmark)")
    ax.scatter([], [], color=PRE, label="Before")
    ax.scatter([], [], color=POST, label="After")
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    _clean(ax)
    _title(fig, ax, "factor_exposures: the portfolio's investing style",
           "Right of the line: leans more to that style than the benchmark. The arrow shows the trade's effect.")
    return fig


def tax_chart(prop):
    tx = prop["tax_impact_estimate"]
    L = pd.DataFrame(tx["lots"])
    fig, ax = plt.subplots(figsize=(8, .5 * max(len(L), 3) + 2))
    if L.empty:
        ax.text(.5, .5, "No lots sold: no tax", ha="center", transform=ax.transAxes)
        return fig
    L = L.sort_values("realized_gain_usd")
    y = np.arange(len(L))
    for i, r in enumerate(L.itertuples()):
        ax.barh(i, r.realized_gain_usd, color=BUY if r.realized_gain_usd < 0 else SELL, height=.6,
                hatch="///" if r.term == "short" else None, edgecolor="white")
        lab = usdk(r.realized_gain_usd, 1) + ("   ! wash-sale risk" if r.wash_sale_risk else "")
        ax.text(r.realized_gain_usd + (4e3 if r.realized_gain_usd >= 0 else -4e3), i, lab, va="center",
                ha="left" if r.realized_gain_usd >= 0 else "right", fontsize=8.5,
                color=BAD if r.wash_sale_risk else INK, fontweight="bold" if r.wash_sale_risk else "normal")
    ax.set_yticks(y, [f"{r.ticker} lot {r.lot_id}\nbought {r.purchase_date} ({r.term})" for r in L.itertuples()],
                  fontsize=8)
    ax.axvline(0, color=INK, lw=1)
    lim = L["realized_gain_usd"].abs().max() * 1.9
    ax.set_xlim(min(-lim * .35, L["realized_gain_usd"].min() * 2.2), lim)
    ax.xaxis.set_major_formatter(lambda v, _: usdk(v))
    ax.set_xlabel("Realised gain (+) or loss (-) when the lot is sold")
    _clean(ax)
    _title(fig, ax, "tax_impact_estimate: what selling each tax lot costs",
           f"Net gain ${tx['net_realized_gain_usd'] / 1e3:,.0f}k -> estimated tax ${tx['estimated_tax_usd'] / 1e3:,.0f}k "
           f"(long-term {tx['tax_rates_assumed']['long_term']:.0%}, short-term {tx['tax_rates_assumed']['short_term']:.0%}, "
           "hatched = held under a year).")
    return fig


def compliance_chart(prop):
    C = [c for c in prop["constraint_compliance_check"]]
    fig, ax = plt.subplots(figsize=(8.6, .62 * len(C) + 1.6))
    for i, c in enumerate(C[::-1]):
        if c["unit"] in ("shares", "lots"):
            ax.text(.05, i, f"{c['post']:g} {c['unit']}  (limit 0)", va="center", ha="left", fontsize=9,
                    transform=ax.get_yaxis_transform())
        else:
            top = max(c["limit"], c["pre"], c["post"]) * 1.2 or 1
            f = lambda v: v / top
            ax.plot([0, 1], [i, i], color=GRID, lw=6, solid_capstyle="round")
            lo, hi = (f(c["limit"]), 1) if c["type"] == "max" else (0, f(c["limit"]))
            ax.plot([lo, hi], [i, i], color="#fbd5c6", lw=6)                     # the forbidden zone
            ax.plot([f(c["limit"])] * 2, [i - .3, i + .3], color=INK, lw=1.5)
            if c["pre"] or c["unit"] != "usd":
                ax.scatter(f(c["pre"]), i, s=50, color=PRE, zorder=3)
            ax.scatter(f(c["post"]), i, s=60, color=POST if c["satisfied"] else BAD, zorder=4)
        fmt = (lambda v: f"${v:,.0f}") if c["unit"] == "usd" else (lambda v: f"{v:.2f}") if c["unit"] == "beta" else \
            (lambda v: f"{v:g}") if c["unit"] in ("shares", "lots") else (lambda v: pct(v))
        ax.text(1.04, i, f"{'PASS' if c['satisfied'] else 'FAIL'}  buffer {fmt(c['buffer'])}", va="center",
                fontsize=9, color=OK if c["satisfied"] else BAD, fontweight="bold",
                transform=ax.get_yaxis_transform())
    ax.set_yticks(range(len(C)), [c["constraint"] for c in C[::-1]], fontsize=8.5)
    ax.set_xlim(-.02, 1.02)
    ax.set_xticks([])
    ax.spines[:].set_visible(False)
    ax.scatter([], [], color=PRE, label="Before")
    ax.scatter([], [], color=POST, label="After")
    ax.plot([], [], color="#fbd5c6", lw=6, label="Not allowed")
    ax.set_ylim(-.6, len(C) - .4)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(.5, 0), ncol=3, fontsize=8.5)
    _title(fig, ax, "constraint_compliance_check: every rule you gave, checked by code",
           "Black tick = your limit. Buffer = how far the 'after' value is from breaking it.")
    return fig


def execution_chart(prop):
    S = pd.DataFrame(prop["execution_notes"]["sequence"])
    fig, ax = plt.subplots(figsize=(8.4, .48 * len(S) + 1.9))
    y = np.arange(len(S))[::-1]
    x = S["percent_of_adv"].clip(lower=1e-6)
    ax.scatter(x, y, s=70, color=np.where(S["action"] == "SELL", SELL, BUY), zorder=3)
    for xi, yi, r in zip(x, y, S.itertuples()):
        ax.text(xi * 1.6, yi, r.order_short,
                va="center", fontsize=8, color=BAD if r.liquidity_flag == "thin" else INK2)
    for v, lab, ha, k in [(.01, "use VWAP above 1% ", "right", .95), (.05, " thin above 5%", "left", 1.05)]:
        ax.axvline(v, color=INK2, ls=":", lw=1)
        ax.text(v * k, len(S) - .45, lab, fontsize=7.5, color=INK2, ha=ha)
    ax.set_xscale("log")
    ax.set_xlim(x.min() / 3, 3)
    ax.set_yticks(y, [f"{r.step}. {r.action} {r.ticker}" for r in S.itertuples()], fontsize=8.5)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v * 100:g}%")
    ax.set_xlabel("Order size as a share of the stock's average daily trading volume (log scale)")
    _clean(ax)
    ax.set_ylim(-.6, len(S) + .2)
    _title(fig, ax, "execution_notes: order of trading and how to place each order",
           "Read top to bottom: sells first (orange) raise the cash for the buys (blue). Far right = hard to trade.")
    return fig


def relaxation_chart(prop):
    R = prop["constraint_relaxation_proposal"]
    opts = R["options"]
    fig, axes = plt.subplots(len(opts), 1, figsize=(8.4, 2.3 * len(opts) + .6), squeeze=False)
    for k, (ax, o) in enumerate(zip(axes[:, 0], opts)):
        ch = o["changes"]
        y = np.arange(len(ch))[::-1]
        for yi, c in zip(y, ch):
            if isinstance(c["to"], bool):
                ax.text(.02, yi, f"{c['constraint'].replace('no_sell.', 'do not sell ').replace('_', ' ')}: drop this rule", va="center", fontsize=9.5,
                        transform=ax.get_yaxis_transform(), color=SELL)
                continue
            top = max(c["from"], c["to"]) * 1.25
            ax.plot([0, 1], [yi, yi], color=GRID, lw=6, solid_capstyle="round")
            ax.scatter(c["from"] / top, yi, s=70, color=BAD, zorder=3)
            ax.scatter(c["to"] / top, yi, s=70, color=OK, zorder=3)
            ax.annotate("", xy=(c["to"] / top, yi), xytext=(c["from"] / top, yi),
                        arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.4, shrinkA=6, shrinkB=6))
            fmt = (lambda v: f"${v:,.0f}") if "gain" in c["constraint"] else (lambda v: f"{v:.2f}") \
                if "beta" in c["constraint"] else (lambda v: pct(v))
            ax.text(c["from"] / top, yi + .28, f"asked {fmt(c['from'])}", ha="center", fontsize=8, color=BAD)
            ax.text(c["to"] / top, yi - .38, f"possible {fmt(c['to'])}", ha="center", fontsize=8, color=OK)
        ax.set_yticks(y, [c["constraint"].replace("_", " ").replace("max ", "").replace(".", " ") for c in ch],
                      fontsize=9)
        ax.set_xlim(-.05, 1.05)
        ax.set_ylim(-.8, len(ch) - .3)
        ax.set_xticks([])
        ax.spines[:].set_visible(False)
        res = o.get("result_if_relaxed") or {}
        rec = "  (recommended)" if k == R.get("recommended") else ""
        ax.set_title(f"Option {k + 1}{rec}: {o.get('label', o['description'])}", fontsize=10.5)
        if res:
            ax.text(0, -.12, f"Then: {res['n_trades']} trades, turnover {pct(res['turnover'])}, volatility "
                    f"{pct(res['volatility_post'])}, beta {res['beta_post']:.2f}, net gains "
                    f"${res['net_realized_gain_usd'] / 1e3:,.0f}k", transform=ax.transAxes, fontsize=8.5, color=INK2)
    fig.suptitle("constraint_relaxation_proposal: the request cannot all be met, what could be", x=.01, ha="left",
                 fontweight="bold", y=1.1)
    fig.text(.01, 1.045, "Red = what you asked for. Green = the smallest change that makes a valid "
             "trade list exist. Everything not shown stays as you said.", color=INK2, fontsize=9.5)
    fig.subplots_adjust(hspace=.9)
    return fig


def all_figures(book, rm, prop, folder) -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    w_pre = rb.weights(book)
    figs = {"01_drift": drift(book, w_pre), "02_correlations": correlations(book, rm)}
    spec = prop["constraint_spec"]
    if prop["feasible"]:
        w_post = pd.Series(prop["weights"]["post"])
        lim = {"beta": spec.get("max_beta"), "volatility": spec.get("max_volatility"),
               "tracking_error_vs_benchmark": spec.get("max_tracking_error")}
        figs.update({
            "03_risk_vs_money": risk_vs_money(book, rm, w_pre, w_post),
            "04_proposed_trades": trades_chart(book, prop),
            "05_pre_post_metrics": metrics_chart(prop, {k: v for k, v in lim.items() if v is not None}),
            "06_sector_exposures": sectors_chart(prop, spec.get("sector_caps")),
            "07_factor_exposures": factors_chart(prop),
            "08_tax_impact": tax_chart(prop),
            "09_constraint_compliance": compliance_chart(prop),
            "10_execution_notes": execution_chart(prop)})
    else:
        figs.update({"03_risk_vs_money": risk_vs_money(book, rm, w_pre),
                     "04_constraint_relaxation": relaxation_chart(prop)})
    paths = []
    for name, fig in figs.items():
        p = folder / f"{name}.png"
        fig.savefig(p, facecolor="white")
        plt.close(fig)
        paths.append(p)
    return paths
