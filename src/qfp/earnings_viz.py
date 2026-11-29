"""Matplotlib versions of the earnings-call explainer figures (one per JSON field)."""
from __future__ import annotations

import textwrap

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Wedge

from . import earnings_nlp as nlp

POS, NEU, CAU = "#257de0", "#c9ced6", "#ec4647"
INK, INK2, GRID = "#161a21", "#5b6372", "#e7e7e7"
ACCENT = "#1f4fa8"
TONE_COL = {"+": POS, "=": NEU, "-": CAU}
GRADE_COL = {"direct": "#9aa3b0", "partial": "#f2a600", "deflect": "#dc3c3d"}
plt.rcParams["text.parse_math"] = False  # transcripts are full of "$" amounts


def _clean(ax):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(colors=INK2)


def sentiment_gauge(score: float, title: str, naive: float | None = None, ax=None):
    if ax is None:
        fig, ax = plt.subplots(figsize=(6.4, 3.8))
    else:
        fig = ax.figure
    bands = [("Dire", CAU, 1), ("Cautious", CAU, .45), ("Balanced", NEU, 1), ("Upbeat", POS, .45), ("Exuberant", POS, 1)]
    ang = lambda v: 180 * (1 - v / 10)
    for i, (name, col, a) in enumerate(bands):
        ax.add_patch(Wedge((0, 0), 1, ang(i * 2 + 2) + .6, ang(i * 2) - .6, width=.22, color=col, alpha=a))
        t = np.radians(ang(i * 2 + 1))
        ax.text(1.17 * np.cos(t), 1.17 * np.sin(t), name, ha="center", va="center", color=INK2, fontsize=10)
    for v in range(0, 11, 2):
        t = np.radians(ang(v))
        ax.text(.68 * np.cos(t), .68 * np.sin(t), str(v), ha="center", va="center", color=INK2, fontsize=9)
    if naive is not None:
        t = np.radians(ang(naive))
        ax.plot([.76 * np.cos(t), 1.02 * np.cos(t)], [.76 * np.sin(t), 1.02 * np.sin(t)], color=INK2, lw=3)
        ax.text(.55 * np.cos(t), .55 * np.sin(t), f"naive {naive:.1f}", ha="center", color=INK2, fontsize=8.5)
    t = np.radians(ang(score))
    ax.plot([0, .85 * np.cos(t)], [0, .85 * np.sin(t)], color=INK, lw=3, solid_capstyle="round")
    ax.add_patch(plt.Circle((0, 0), .045, color=INK))
    ax.text(0, -.25, f"{score:.1f}", ha="center", fontsize=26, fontweight="bold", color=INK)
    ax.text(.2, -.25, "/ 10", ha="left", fontsize=12, color=INK2)
    ax.set_xlim(-1.4, 1.4); ax.set_ylim(-.4, 1.3); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    return fig


def tone_bars(rows: dict, title: str):
    """rows = {"Whole call": {"positive":..,"neutral":..,"cautious":..}, ...}"""
    fig, ax = plt.subplots(figsize=(8.5, 0.75 * len(rows) + 1.2))
    names = list(rows)[::-1]
    for y, n in enumerate(names):
        left = 0
        for k, col, txt in [("positive", POS, "white"), ("neutral", NEU, INK), ("cautious", CAU, "white")]:
            w = rows[n][k]
            ax.barh(y, w - .4, left=left, color=col, height=.6)
            if w >= 6:
                ax.text(left + w / 2, y, f"{w}%", ha="center", va="center", color=txt, fontsize=10, fontweight="bold")
            left += w
    ax.set_yticks(range(len(names)), names, fontsize=10.5)
    ax.set_xlim(0, 100); ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True); _clean(ax)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in (POS, NEU, CAU)],
              labels=["Positive", "Neutral", "Cautious"], ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0))
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=28)
    fig.tight_layout()
    return fig


def tone_ribbon(tr: dict, title: str, wpm: int = 150):
    """One tick per sentence along the call. Real transcripts have no timestamps, so
    position = cumulative words / words-per-minute (an approximate clock)."""
    lanes, pos, ticks, qa_start = {}, 0, [], None
    for g in tr["segments"]:
        for tone, x in g["s"]:
            n = len(x.split())
            if g["section"] == "qa" and qa_start is None:
                qa_start = pos / wpm
            if g["role"] == "Management":
                lane = g["speaker"]
            elif g["role"] == "Analyst":
                lane = "Analysts (questions)"
            else:
                lane = None
            if lane and not g.get("boilerplate"):
                lanes.setdefault(lane, len(lanes))
                ticks.append((pos / wpm, lane, tone))
            pos += n
    names = sorted(lanes, key=lambda k: (k.startswith("Analysts"), lanes[k]))
    fig, ax = plt.subplots(figsize=(11, 0.55 * len(names) + 1.4))
    if qa_start is not None:
        ax.axvspan(qa_start, pos / wpm, color="#e8eefa", zorder=0)
        ax.text(qa_start + .2, len(names) - .35, "Q&A", color=ACCENT, fontsize=9, fontweight="bold")
        ax.text(.2, len(names) - .35, "PREPARED REMARKS", color=ACCENT, fontsize=9, fontweight="bold")
    for t, lane, tone in ticks:
        y = len(names) - 1 - names.index(lane)
        ax.plot([t, t], [y - .3, y + .3], color=TONE_COL[tone], lw=2.2, solid_capstyle="butt")
    ax.set_yticks(range(len(names)), names[::-1], fontsize=9.5)
    ax.set_ylim(-.6, len(names) - .1); ax.set_xlim(0, pos / wpm)
    ax.set_xlabel(f"Approximate minutes into the call ({wpm} words per minute)", color=INK2)
    ax.grid(axis="x", color=GRID); _clean(ax)
    ax.legend(handles=[plt.Line2D([], [], color=c, lw=3) for c in (POS, NEU, CAU)],
              labels=["Positive", "Neutral", "Cautious"], ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0))
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=26)
    fig.tight_layout()
    return fig


def hedge_bars(counts: dict, title: str):
    words = sorted(counts, key=lambda w: (counts[w], w))
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.barh(words, [counts[w] for w in words], color=CAU, height=.6)
    for i, w in enumerate(words):
        ax.text(counts[w] + .05, i, str(counts[w]), va="center", color=INK, fontsize=10)
    ax.set_yticks(range(len(words)), words, fontfamily="monospace")
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.set_xlabel("Occurrences (management only, negations and disclaimer removed)", color=INK2)
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True); _clean(ax)
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    fig.tight_layout()
    return fig


def enum_badges(labels: dict, title: str):
    rows = [("Guidance direction", "guidance_direction", "guidance_evidence"),
            ("Capex tone", "capex_tone", "capex_evidence"),
            ("Forward-looking specificity", "forward_looking_specificity", "specificity_evidence")]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 100)
    y = 92
    for name, key, ev in rows:
        ax.text(0, y, name, fontsize=12, fontweight="bold", color=INK, va="center")
        x = 0
        for opt in nlp.ENUMS[key]:
            w = 1.15 * len(opt) + 4
            on = opt == labels[key]
            ax.add_patch(FancyBboxPatch((x, y - 11), w, 6, boxstyle="round,pad=0,rounding_size=3",
                                        fc=ACCENT if on else "white", ec=ACCENT if on else "#c2c7cf",
                                        ls="-" if on else "--", lw=1))
            ax.text(x + w / 2, y - 8, ("✓ " if on else "") + opt, ha="center", va="center", fontsize=9,
                    color="white" if on else INK2, fontfamily="monospace")
            x += w + 1.5
        ax.text(0, y - 16, "\n".join(textwrap.wrap(labels.get(ev, ""), 150)), fontsize=9, color=INK2, va="top", style="italic")
        y -= 33
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    return fig


def qa_chart(tr: dict, labels: dict, title: str):
    qa = labels["qa"]
    fig, ax = plt.subplots(figsize=(10, 0.48 * len(qa) + 1.4))
    cols = ["direct", "partial", "deflect"]
    for i, q in enumerate(qa):
        y = len(qa) - 1 - i
        ax.plot([0, 2], [y, y], color="#c2c7cf", ls=":", lw=1, zorder=1)
        x = cols.index(q["grade"])
        ax.scatter([x], [y], s=110, color=GRADE_COL[q["grade"]], edgecolor="white", lw=1.5, zorder=3)
        asker = tr["segments"][q["question_turn"]]["speaker"]
        ax.text(-0.15, y, f"Q{q['q']}  {q['topic']}  ({asker})", ha="right", va="center", fontsize=9.5, color=INK)
    ax.set_xticks([0, 1, 2], ["direct (0)", "partial (0.5)", "deflect (1)"], fontsize=10)
    ax.xaxis.tick_top()
    ax.set_yticks([]); ax.set_xlim(-.3, 2.3); ax.set_ylim(-.7, len(qa) - .3)
    for x in range(3):
        ax.axvline(x, color=GRID, zorder=0)
    _clean(ax); ax.spines["bottom"].set_visible(False)
    score = nlp.defensiveness_score(tr)
    fig.suptitle(f"{title}\nDefensiveness = 10 × mean grade = {score:.1f} / 10", x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    return fig


def quote_cards(tr: dict, labels: dict, title: str):
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 100)
    y = 95
    for n, c in enumerate(labels["cautious_phrases"], 1):
        q = nlp.quote_context(tr, c["phrase"]) or {"quote": c["phrase"], "speaker": "?", "timestamp": "?"}
        ax.text(0, y, str(n), fontsize=20, fontweight="bold", color=CAU, va="top")
        ax.text(5, y, "\n".join(textwrap.wrap(f"“…{q['quote']}…”", 110)), fontsize=11, color=INK, va="top")
        ax.text(5, y - 10, f"{q['speaker']}  ·  {q['timestamp']}", fontsize=9, color=INK2, va="top", fontfamily="monospace")
        ax.text(5, y - 15, "\n".join(textwrap.wrap(c["why"], 140)), fontsize=9, color=INK2, va="top")
        y -= 32
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    return fig


def then_vs_now(labels: dict, title: str, then_label: str, now_label: str):
    rows = labels["then_vs_now"]
    fig, ax = plt.subplots(figsize=(11, 1.15 * len(rows) + 1.8))
    ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 100)
    top = 90
    for x, h in [(0, "TOPIC"), (22, then_label.upper()), (61, now_label.upper())]:
        ax.text(x, top, h, fontsize=9, color=INK2, fontfamily="monospace")
    step = 70 / len(rows)
    for i, r in enumerate(rows):
        y = top - 8 - i * step
        ax.text(0, y, "\n".join(textwrap.wrap(r["topic"], 22)), fontsize=10, fontweight="bold", color=INK, va="top")
        ax.text(22, y, "\n".join(textwrap.wrap(r["then"], 48)), fontsize=9.5, color=INK2, va="top")
        ax.text(61, y, "\n".join(textwrap.wrap(r["now"], 48)), fontsize=9.5, color=INK, va="top")
        ax.plot([0, 100], [y + 2.5, y + 2.5], color=GRID, lw=1)
    ax.text(0, 2, "\n".join(textwrap.wrap("Shift: " + labels["biggest_narrative_shift_vs_prior_quarter"], 130)),
            fontsize=10.5, color=ACCENT, va="bottom")
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    return fig


# ---------------------------------------------------------------- two-call comparisons
CALM, CRISIS = "#4f7cac", CAU


def compare_gauges(calls: dict, title: str):
    """calls = {name: labels}; one gauge per call, side by side."""
    fig, axes = plt.subplots(1, len(calls), figsize=(6.2 * len(calls), 3.9))
    for ax, (name, L) in zip(np.atleast_1d(axes), calls.items()):
        sentiment_gauge(L["overall_sentiment_score"], name, L.get("naive_sentiment_score"), ax=ax)
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout()
    return fig


def hedge_pair(counts: dict, rates: dict, title: str, colors=(CALM, CRISIS)):
    """counts = {name: {word: n}}, rates = {name: hits per 10k management words}."""
    names = list(counts)
    words = sorted(set().union(*[c for c in counts.values()]),
                   key=lambda w: (sum(c.get(w, 0) for c in counts.values()), w))
    words = [w for w in words if any(c.get(w, 0) for c in counts.values())] or words
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11, 0.32 * len(words) + 2.2), gridspec_kw={"width_ratios": [3, 1.2]})
    h = 0.8 / len(names)
    for k, (n, col) in enumerate(zip(names, colors)):
        ys = [i + (len(names) - 1) / 2 * h - k * h for i in range(len(words))]
        ax.barh(ys, [counts[n].get(w, 0) for w in words], height=h * .9, color=col, label=n)
    ax.set_yticks(range(len(words)), words, fontfamily="monospace", fontsize=9)
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.set_xlabel("Occurrences in management speech", color=INK2)
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True); _clean(ax)
    ax.legend(frameon=False, loc="lower right")
    ax2.bar(names, [rates[n] for n in names], color=colors[:len(names)], width=.6)
    for i, n in enumerate(names):
        ax2.text(i, rates[n], f"{rates[n]:.1f}", ha="center", va="bottom", fontsize=11, fontweight="bold", color=INK)
    ax2.set_ylabel("Hedge words per 10,000 management words", color=INK2)
    ax2.tick_params(axis="x", labelsize=9); _clean(ax2); ax2.spines["left"].set_visible(True)
    ax2.set_ylim(0, max(rates.values()) * 1.25 + .5)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    return fig


def enum_compare(calls: dict, title: str, colors=(CALM, CRISIS)):
    """One row per categorical field; each call's answer is marked on the list of options."""
    rows = [("Guidance direction", "guidance_direction"), ("Capex tone", "capex_tone"),
            ("Forward-looking specificity", "forward_looking_specificity")]
    names = list(calls)
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 100)
    y = 88
    for name, key in rows:
        ax.text(0, y, name, fontsize=12, fontweight="bold", color=INK, va="center")
        x = 0
        for opt in nlp.ENUMS[key]:
            w = 1.15 * len(opt) + 4
            who = [i for i, n in enumerate(names) if calls[n][key] == opt]
            ec = colors[who[0]] if who else "#c2c7cf"
            ax.add_patch(FancyBboxPatch((x, y - 11), w, 6, boxstyle="round,pad=0,rounding_size=3",
                                        fc="white", ec=ec, ls="-" if who else "--", lw=2 if who else 1))
            ax.text(x + w / 2, y - 8, opt, ha="center", va="center", fontsize=9, color=INK if who else INK2,
                    fontfamily="monospace", fontweight="bold" if who else "normal")
            for j, i in enumerate(who):
                ax.text(x + w / 2, y - 14.5 - 5 * j, names[i], ha="center", va="center",
                        fontsize=8, color="white", bbox=dict(boxstyle="round,pad=0.25", fc=colors[i], ec="none"))
            x += w + 1.5
        y -= 31
    ax.set_title(title, loc="left", fontsize=12, color=INK)
    return fig


def qa_compare(calls: dict, title: str, colors=(CALM, CRISIS)):
    """calls = {name: (transcript, labels)}: share of questions per grade, and the score."""
    names = list(calls)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11, 0.9 * len(names) + 1.9), gridspec_kw={"width_ratios": [3, 1.2]})
    for y, n in enumerate(names[::-1]):
        qa = calls[n][1]["qa"]
        left = 0
        for g in ["direct", "partial", "deflect"]:
            k = sum(q["grade"] == g for q in qa)
            ax.barh(y, k, left=left, color=GRADE_COL[g], height=.6)
            if k:
                ax.text(left + k / 2, y, str(k), ha="center", va="center", color="white", fontsize=10, fontweight="bold")
            left += k
        ax.text(left + .2, y, f"{len(qa)} questions", va="center", color=INK2, fontsize=9)
    ax.set_yticks(range(len(names)), names[::-1], fontsize=10)
    ax.set_xlabel("Number of analyst questions", color=INK2)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=GRADE_COL[g]) for g in GRADE_COL],
              labels=["direct (0)", "partial (0.5)", "deflect (1)"], ncol=3, frameon=False, loc="lower left",
              bbox_to_anchor=(0, 1.0))
    _clean(ax); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    sc = [nlp.defensiveness_score(calls[n][0]) for n in names]
    ax2.bar(names, sc, color=colors[:len(names)], width=.6)
    for i, v in enumerate(sc):
        ax2.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=11, fontweight="bold", color=INK)
    ax2.set_ylim(0, 10); ax2.set_ylabel("Defensiveness score (0-10)", color=INK2)
    ax2.tick_params(axis="x", labelsize=9); _clean(ax2); ax2.spines["left"].set_visible(True)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    return fig


def signal_panel(rows: list, names: tuple, title: str, colors=(CALM, CRISIS)):
    """Small multiples, one per field. rows = [{"field", "a", "b", "lo", "hi", "worse": "up"|"down",
    "fmt", "ticks"(optional list of (value, label))}]. Each panel shows where the two calls sit."""
    fig, axes = plt.subplots(len(rows), 1, figsize=(10, 0.95 * len(rows) + 1.0))
    for ax, r in zip(np.atleast_1d(axes), rows):
        a, b = r["a"], r["b"]
        ax.plot([r["lo"], r["hi"]], [0, 0], color=GRID, lw=6, solid_capstyle="round", zorder=1)
        ax.annotate("", xy=(b, 0), xytext=(a, 0), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.4), zorder=2)
        for v, col, n, dy in [(a, colors[0], names[0], 1), (b, colors[1], names[1], -1)]:
            ax.scatter([v], [0], s=120, color=col, edgecolor="white", lw=1.5, zorder=3)
            shown = dict(r["ticks"]).get(v, v) if "ticks" in r else (r["fmt"].format(v) if "fmt" in r else v)
            ax.text(v, .55 * dy, f"{n}: {shown}", ha="center",
                    va="bottom" if dy > 0 else "top", fontsize=8.5, color=col, fontweight="bold")
        ax.set_xlim(r["lo"] - (r["hi"] - r["lo"]) * .04, r["hi"] + (r["hi"] - r["lo"]) * .04)
        ax.set_ylim(-1.3, 1.3); ax.set_yticks([])
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(colors=INK2, labelsize=8)
        if "ticks" in r:
            ax.set_xticks([t for t, _ in r["ticks"]], [l for _, l in r["ticks"]])
        ax.set_ylabel(r["field"], rotation=0, ha="right", va="center", fontsize=9.5, color=INK, labelpad=10)
        worse = "worse →" if r["worse"] == "up" else "← worse"
        ax.text(1.0 if r["worse"] == "up" else 0.0, 1.02, worse, transform=ax.transAxes,
                ha="right" if r["worse"] == "up" else "left", va="bottom", fontsize=8, color=CAU)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    return fig
