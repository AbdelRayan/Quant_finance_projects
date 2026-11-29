"""Figures for the fraud detector: one per output of the prompt, each with a plain-words subtitle."""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm, LinearSegmentedColormap

from . import forensic as fx

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, GREEN, RED, GREY, AMBER = "#257de0", "#f47230", "#008a17", "#ec4647", "#a9b0bb", "#c98a00"
SERIES = [BLUE, ORANGE, "#7a5bd6", "#1aa39a"]
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.titlesize": 12.5, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "figure.dpi": 110, "savefig.dpi": 160,
                     "savefig.bbox": "tight", "text.parse_math": False})


def _clean(ax, grid="y"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=.8)
        ax.set_axisbelow(True)


def _title(ax, title, sub):
    ax.set_title(title, pad=30)
    ax.text(0, 1.02, sub, transform=ax.transAxes, color=INK2, fontsize=9.5, va="bottom")


def _years(ax, years):
    ax.set_xticks(list(years))
    ax.set_xticklabels([str(y) for y in years])


def _save(fig, path):
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path)
        plt.close(fig)
    return fig


# ------------------------------------------------------------------ panel-wide
def m_score_heatmap(P: pd.DataFrame, names: dict | None = None, path=None, highlight=()):
    """Companies x years, coloured by distance from the -1.78 line (orange = above = suspicious)."""
    t = P.pivot(index="company", columns="year", values="m_score").dropna(axis=1, how="all")
    t = t.loc[t.iloc[:, -1].sort_values(ascending=False).index]
    cmap = LinearSegmentedColormap.from_list("div", ["#1c5cab", "#cfe0f6", "#f2f2f2", "#fbd3bd", "#c2410c"])
    fig, ax = plt.subplots(figsize=(7.8, 0.36 * len(t) + 1.8))
    ax.imshow(t.values, cmap=cmap, norm=TwoSlopeNorm(fx.BENEISH_THRESHOLD, -3.2, -0.8), aspect="auto")
    for i in range(t.shape[0]):
        for j in range(t.shape[1]):
            v = t.values[i, j]
            if np.isfinite(v):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8.5,
                        color=INK, fontweight="bold" if v > fx.BENEISH_THRESHOLD else "normal")
    labels = [f"{c}  {names.get(c, '')}" if names else c for c in t.index]
    ax.set_yticks(range(len(t)), labels)
    for lab, c in zip(ax.get_yticklabels(), t.index):
        if c in highlight:
            lab.set_fontweight("bold")
    ax.set_xticks(range(t.shape[1]), [str(c) for c in t.columns])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    _title(ax, "Beneish M-Score by company and year",
           "Bold numbers are above -1.78, Beneish's 'likely manipulator' line. Orange = above, blue = below.")
    return _save(fig, path)


def peer_scatter(P: pd.DataFrame, year: int, names: dict | None = None, highlight=(), path=None):
    """Latest year: M-Score (x) vs cash conversion (y). Bottom right = suspicious on both."""
    d = P[P["year"] == year].dropna(subset=["m_score", "cash_conversion"])
    fig, ax = plt.subplots(figsize=(7.6, 5.2))
    ax.axvline(fx.BENEISH_THRESHOLD, color=INK2, lw=1, ls="--")
    ax.axhline(0.8, color=INK2, lw=1, ls="--")
    ax.fill_between([fx.BENEISH_THRESHOLD, max(d["m_score"].max() + .2, -1.2)], -0.1, 0.8, color="#fde4d6", zorder=0)
    for _, r in d.iterrows():
        hi = r["company"] in highlight
        ax.scatter(r["m_score"], r["cash_conversion"], s=90 if hi else 55, color=ORANGE if hi else BLUE,
                   edgecolor="white", lw=1.5, zorder=3)
        if hi:
            ax.annotate(r["company"], (r["m_score"], r["cash_conversion"]), xytext=(7, 5), textcoords="offset points",
                        fontsize=9, color=INK, fontweight="bold")
    ax.set_xlabel("Beneish M-Score (right of the dashed line = 'likely manipulator')")
    ax.set_ylabel("Cash conversion = operating cash flow / net income")
    ax.text(fx.BENEISH_THRESHOLD + .03, 0.78, "danger corner: high M-Score\nand profit not arriving as cash",
            fontsize=8.5, color="#9a3412", va="top")
    ax.set_ylim(-0.1, max(2.0, min(d["cash_conversion"].max() * 1.1, 3.0)))
    others = len(d) - sum(d["company"].isin(highlight))
    ax.text(0.01, 0.98, f"blue = the {others} other companies", transform=ax.transAxes, fontsize=8.5,
            color=INK2, va="top")
    _clean(ax, "both")
    _title(ax, f"Which companies look suspicious on the numbers alone? ({year})",
           "Each dot is one company. Dashed lines: M-Score -1.78 and cash conversion 0.8.")
    return _save(fig, path)


# ------------------------------------------------------------------ one company
def m_score_parts(r: pd.DataFrame, company: str, path=None):
    """Left: M-Score over time vs the line. Right: what pushed it up in the latest year."""
    c = fx.beneish_contributions(r).dropna(how="all")
    if r["m_score"].dropna().empty:   # a missing line item (e.g. no COGS tag) leaves no M-Score
        print(f"{company}: no M-Score (missing line items), figure skipped")
        return None
    last = c.index[-1]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.6), gridspec_kw={"width_ratios": [1, 1.25]})
    m = r["m_score"].dropna()
    a1.axhline(fx.BENEISH_THRESHOLD, color=RED, lw=1.2, ls="--")
    a1.text(m.index[0], fx.BENEISH_THRESHOLD + .03, "-1.78: likely manipulator above", color=RED, fontsize=8.5, va="bottom")
    a1.plot(m.index, m.values, color=BLUE, lw=2, marker="o", ms=7, mec="white", mew=1.5)
    for y, v in m.items():
        a1.annotate(f"{v:.2f}", (y, v), xytext=(0, -15), textcoords="offset points", ha="center", fontsize=8.5)
    _years(a1, m.index)
    a1.set_ylabel("M-Score")
    _clean(a1)
    _title(a1, f"{company}: Beneish M-Score", "Higher = more signs of pushed earnings.")
    s = c.loc[last].sort_values()
    cols = [ORANGE if v > 0 else BLUE for v in s]
    a2.barh(range(len(s)), s.values, color=cols, height=.6)
    a2.axvline(0, color=INK2, lw=.8)
    a2.set_yticks(range(len(s)), [f"{k}  {textwrap.shorten(fx.BENEISH_PLAIN[k], 46, placeholder='…')}" for k in s.index],
                  fontsize=8.5)
    for i, (k, v) in enumerate(s.items()):
        a2.text(v + (.01 if v >= 0 else -.01), i, f"{v:+.2f}  (ratio {r.loc[last, k]:.2f})", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
    lim = max(abs(s).max() * 1.9, .15)
    a2.set_xlim(-lim, lim)
    a2.set_xlabel("Points added to the M-Score vs a steady company (ratios = 1, accruals = 0)")
    _clean(a2, "x")
    _title(a2, f"What drives it in {last}", "Orange pushes the score up (worse), blue pulls it down.")
    fig.tight_layout()
    return _save(fig, path)


def working_capital_days(r: pd.DataFrame, company: str, path=None):
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    items = [("dso", "DSO: days customers take to pay", BLUE), ("dio", "DIO: days stock sits unsold", ORANGE),
             ("dpo", "DPO: days we take to pay suppliers", "#7a5bd6")]
    for k, lab, col in items:
        s = r[k].dropna()
        if s.abs().sum() == 0:
            continue
        ax.plot(s.index, s.values, color=col, lw=2, marker="o", ms=7, mec="white", mew=1.5, label=lab)
        ax.annotate(f"{s.iloc[-1]:.0f} d", (s.index[-1], s.iloc[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9, color=INK)
        ax.annotate(f"{s.iloc[0]:.0f} d", (s.index[0], s.iloc[0]), xytext=(-8, 0), textcoords="offset points",
                    va="center", ha="right", fontsize=9, color=INK)
    _years(ax, r.index)
    ax.set_ylabel("Days")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, loc="upper left", fontsize=8.5)
    _clean(ax)
    _title(ax, f"{company}: working-capital days",
           "Rising DSO with steady growth = sales not being collected. Rising DIO = unsold stock piling up.")
    return _save(fig, path)


def cash_vs_profit(fin: pd.DataFrame, r: pd.DataFrame, company: str, unit="m", path=None):
    """Net income vs operating cash flow per year; the gap is the accrual."""
    f = fin.loc[r.index]
    x = np.arange(len(f))
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    ax.bar(x - .2, f["net_income"], .38, color=GREY, label="Net income (profit reported)")
    ax.bar(x + .2, f["cfo"], .38, color=BLUE, label="Operating cash flow (cash that came in)")
    for i, y in enumerate(f.index):
        cc = r.loc[y, "cash_conversion"]
        ax.text(i, max(f.loc[y, "net_income"], f.loc[y, "cfo"]) * 1.03, f"{cc:.2f}x", ha="center", fontsize=9,
                color=RED if cc < 0.8 else INK, fontweight="bold" if cc < 0.8 else "normal")
    ax.set_xticks(x, [str(y) for y in f.index])
    ax.set_ylabel(f"Money ({unit})")
    ax.legend(frameon=False, loc="upper left", fontsize=8.5)
    _clean(ax)
    _title(ax, f"{company}: is the profit turning into cash?",
           "Number on top = cash conversion (cash / profit). Red = below 0.8: profit not backed by cash.")
    return _save(fig, path)


def margins(r: pd.DataFrame, company: str, path=None):
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    for k, lab, col in [("gross_margin", "Gross margin (revenue minus cost of goods, % of revenue)", BLUE),
                        ("sga_pct_revenue", "SG&A (overheads) as % of revenue", ORANGE)]:
        s = r[k].dropna() * 100
        ax.plot(s.index, s.values, color=col, lw=2, marker="o", ms=7, mec="white", mew=1.5, label=lab)
        ax.annotate(f"{s.iloc[-1]:.1f}%", (s.index[-1], s.iloc[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9)
    _years(ax, r.index)
    ax.set_ylabel("% of revenue")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, loc="lower left", fontsize=8.5)
    _clean(ax)
    _title(ax, f"{company}: margins", "Falling gross margin while sales jump often means discounts to push volume.")
    return _save(fig, path)


def altman(r: pd.DataFrame, company: str, path=None):
    model = r["altman_model"].iloc[0]
    lo, hi = fx.ALTMAN_ZONES[model]
    s = r["altman_z"].dropna()
    top = max(s.max() * 1.15, hi * 1.4)
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    ax.axhspan(0, lo, color="#fde2e2", zorder=0)
    ax.axhspan(lo, hi, color="#fff4d6", zorder=0)
    ax.axhspan(hi, top, color="#e3f4e5", zorder=0)
    for yv, lab in [(lo / 2, "distress"), ((lo + hi) / 2, "grey zone"), ((hi + top) / 2, "safe")]:
        ax.text(s.index[0] - .45, yv, lab, fontsize=8.5, color=INK2, va="center")
    ax.plot(s.index, s.values, color=INK, lw=2, marker="o", ms=7, mec="white", mew=1.5)
    for y, v in s.items():
        ax.annotate(f"{v:.2f}", (y, v), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=8.5)
    _years(ax, s.index)
    ax.set_xlim(s.index[0] - .5, s.index[-1] + .4)
    ax.set_ylim(0, top)
    ax.set_ylabel(f"Altman {model}")
    _clean(ax, None)
    _title(ax, f"{company}: Altman {model}-Score (bankruptcy risk)",
           "It measures distress, not fraud: a company faking profits can look 'safe' here.")
    return _save(fig, path)


def flag_timeline(r: pd.DataFrame, company: str, path=None):
    f = fx.red_flags(r)
    rules = [x for x in fx.RULES]
    years = list(r.index[1:])
    fig, ax = plt.subplots(figsize=(7.6, 0.42 * len(rules) + 1.6))
    for i, (rid, text, _) in enumerate(rules):
        for j, y in enumerate(years):
            hit = ((f["rule"] == rid) & (f["year"] == y)).any()
            ax.scatter(j, i, s=150 if hit else 40, color=RED if hit else "#eeeeee", edgecolor="white", lw=1.5, zorder=3)
    ax.set_yticks(range(len(rules)), [t for _, t, _ in rules], fontsize=8.5)
    ax.set_xticks(range(len(years)), [str(y) for y in years])
    ax.invert_yaxis()
    ax.set_xlim(-.6, len(years) - .4)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    _title(ax, f"{company}: numbers-only red flags", f"Red dot = rule fired that year. Numbers-only risk score: "
           f"{fx.quant_risk_score(r)} / 10.")
    return _save(fig, path)


# ------------------------------------------------------------------ LLM outputs
PATTERN_PLAIN = {
    "channel_stuffing": "pushing stock onto distributors early",
    "premature_revenue_recognition": "booking sales before they are earned",
    "capitalized_expenses": "treating costs as assets",
    "related_party_transactions": "deals with insiders' firms",
    "inventory_obsolescence_hiding": "not writing off dead stock",
    "receivables_quality_deterioration": "customers not really paying",
    "off_balance_sheet_concealment": "hiding debts off the books",
    "cookie_jar_reserves": "saving profit for later",
    "round_tripping": "money going out and coming back as sales",
    "none_yet": "no known pattern yet",
}


def gap_cards(answer: dict, company: str, path=None):
    """One row per gap: severity bar, pattern, the number, the quote and whether code verified it."""
    gaps = sorted(answer.get("gaps", []), key=lambda g: -g.get("severity_score", 0))
    n = max(1, len(gaps))
    fig, ax = plt.subplots(figsize=(11.5, 1.35 * n + 1.3))
    ax.set_xlim(0, 10)
    ax.set_ylim(n - .5, -.7)
    ax.axis("off")
    for i, g in enumerate(gaps):
        sev = g["severity_score"]
        col = RED if sev >= 7 else (AMBER if sev >= 4 else GREY)
        ax.add_patch(plt.Rectangle((0, i - .32), sev / 10 * 1.6, .22, color=col))
        ax.add_patch(plt.Rectangle((0, i - .32), 1.6, .22, fill=False, ec=GRID))
        ax.text(0, i - .42, f"{g['gap_id']}   severity {sev:.1f}", fontsize=9, fontweight="bold", va="bottom")
        pat = g["fraud_pattern_match"]
        ax.text(0, i + .02, textwrap.fill(f"{pat.replace('_', ' ')}: {PATTERN_PLAIN.get(pat, '')}", 30),
                fontsize=8, color=INK2, va="top")
        ax.text(2.25, i - .42, "Numbers: " + textwrap.fill(g["metric_trend"], 92), fontsize=8.5, va="top")
        c = g["contradictory_management_claim"]
        ok = g.get("checks", {}).get("passed")
        mark = {True: "✓ quote + numbers verified", False: "✗ " + "; ".join(g["checks"]["problems"]),
                None: "(not checked)"}[ok]
        ax.text(2.25, i + .02, textwrap.fill(f"Management: “{c['quote']}”  ({c['source_id']}, {c['date']})", 96),
                fontsize=8.5, style="italic", va="top", color="#9a3412")
        ax.text(2.25, i + .32, mark, fontsize=8, va="top", color=GREEN if ok else RED)
    if not gaps:
        ax.text(0, 0, "No narrative-vs-numbers gaps found: the story matches the numbers.", fontsize=11, color=GREEN)
    ax.set_title(f"{company}: narrative-vs-numbers gaps", loc="left", pad=22, fontweight="bold")
    ax.text(0, -.62, "Each row: what the numbers say, what management said, and whether code found the quote "
            "word for word in the source.", fontsize=9.5, color=INK2)
    return _save(fig, path)


def risk_scores(rows: list[dict], path=None):
    """Composite risk (LLM, numbers + words) vs numbers-only score, per analysed company."""
    d = pd.DataFrame(rows)
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(7.6, 0.7 * len(d) + 1.8))
    ax.barh(y - .18, d["quant_score"], .34, color=GREY, label="Numbers only (rules fired)")
    ax.barh(y + .18, d["composite_risk_score"], .34, color=ORANGE, label="Composite (numbers + management's words)")
    for i, r in d.iterrows():
        ax.text(r["quant_score"] + .1, i - .18, f"{r['quant_score']:.1f}", va="center", fontsize=8.5)
        ax.text(r["composite_risk_score"] + .1, i + .18, f"{r['composite_risk_score']:.1f}  {r['recommendation'].upper()}",
                va="center", fontsize=8.5, fontweight="bold")
    ax.set_yticks(y, d["company"])
    ax.invert_yaxis()
    ax.set_xlim(0, 11.5)
    ax.set_xlabel("Risk score, 1 (clean) to 10 (almost certainly fraud)")
    ax.legend(frameon=False, loc="lower right", fontsize=8.5)
    _clean(ax, "x")
    _title(ax, "Composite risk score and recommendation", "The words can raise or lower what the numbers say.")
    return _save(fig, path)
