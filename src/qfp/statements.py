"""Project 10: financial statement analyzer. Parse messy multi-year statements, normalise labels,
run integrity / trend / ratio / divergence checks in code, and measure detection on injected errors.

Pipeline:  read_statement(path) -> normalise(labels) -> to_standard() -> run_checks() -> flags
Claude is used only (a) to map labels the rules could not map, and (b) to interpret the flags.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

STANDARD = ["cash", "receivables", "inventories", "total_current_assets", "ppe", "intangibles",
            "total_non_current_assets", "total_assets", "payables", "borrowings", "total_current_liabilities",
            "total_liabilities", "total_equity", "total_liabilities_and_equity", "revenue", "cogs",
            "operating_income", "net_income", "op_cash_flow", "dividends_paid", "share_repurchases",
            "cash_end_of_period"]
SUBTOTALS = ["total_current_assets", "total_non_current_assets", "total_assets", "total_current_liabilities",
             "total_liabilities", "total_equity", "total_liabilities_and_equity"]
REQUIRED = ["total_assets", "total_current_assets", "total_current_liabilities", "total_equity",
            "total_liabilities_and_equity", "revenue", "net_income"]
NONNEGATIVE = ["cash", "receivables", "inventories", "total_current_assets", "ppe", "intangibles",
               "total_non_current_assets", "total_assets", "payables", "borrowings", "total_current_liabilities",
               "total_liabilities", "total_liabilities_and_equity", "revenue", "cogs", "cash_end_of_period"]

# Label rules, checked in order: the most specific phrases first ("total current assets" before "total assets").
RULES = [
    (r"total\s+liabilities\s+(and|&)\s+(stockholders'?|shareholders'?|share\s*owners'?|)\s*(equity|deficit)|total\s+equity\s+and\s+liabilities", "total_liabilities_and_equity"),
    (r"total\s+current\s+assets", "total_current_assets"),
    (r"total\s+(non[-\s]?current|long[-\s]term)\s+assets", "total_non_current_assets"),
    (r"^total\s+assets", "total_assets"),
    (r"total\s+current\s+liabilities", "total_current_liabilities"),
    (r"^total\s+liabilities$", "total_liabilities"),
    (r"total\s+(stockholders'?|shareholders'?|share\s*owners'?)?\s*equity|^total\s+equity", "total_equity"),
    (r"cash\s+(and|&)\s+cash\s+equivalents.*(end\s+of|closing|ending)|(end\s+of|closing).*(year|period).*cash|cash.*end\s+of\s+(year|period)", "cash_end_of_period"),
    (r"^cash\s+(and|&)\s+(cash\s+)?equivalents|^cash$|^cash\s+at\s+bank", "cash"),
    (r"(trade|accounts)\s+receivables?|receivables?,?\s+net|^receivables", "receivables"),
    (r"inventor", "inventories"),
    (r"property,?\s+plant\s+(and|&)\s+equipment|^pp&e|tangible\s+fixed\s+assets", "ppe"),
    (r"goodwill\s+and\s+(other\s+)?intangible|intangible\s+assets", "intangibles"),
    (r"(trade|accounts)\s+payables?|^payables", "payables"),
    (r"long[-\s]term\s+debt|borrowings|notes\s+payable,?\s+non|term\s+debt", "borrowings"),
    (r"^(total\s+)?(net\s+)?(revenues?|sales|net\s+sales|turnover)$|total\s+net\s+sales|total\s+revenues?", "revenue"),
    (r"cost\s+of\s+(goods\s+sold|sales|revenues?|products\s+sold)|total\s+cost\s+of\s+sales", "cogs"),
    (r"operating\s+(income|profit)|income\s+from\s+operations|^ebit$", "operating_income"),
    (r"net\s+cash\s+(provided\s+by|from|generated\s+by)\s+(\(used\s+for\)\s+)?operating|cash\s+(generated\s+)?(from|by)\s+(operations|operating\s+activities)|operating\s+cash\s+flow", "op_cash_flow"),
    (r"^(consolidated\s+)?net\s+(income|earnings|profit)(\s+attributable\s+to\s+.*)?$|profit\s+for\s+the\s+(year|period)|^net\s+income", "net_income"),
    (r"dividends\s+paid|payments?\s+(of|for)\s+dividends|cash\s+dividends", "dividends_paid"),
    (r"repurchases?\s+of\s+(common\s+)?stock|purchases?\s+of\s+(stock\s+for\s+)?treasury|share\s+(buy[-\s]?backs?|repurchases?)|purchase\s+of\s+company\s+stock", "share_repurchases"),
]
UNIT_WORDS = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


# --------------------------------------------------------------------------- 1. parse
def _num(x):
    """'(1,234)' -> -1234; '—' / '-' -> 0; '12.5%' -> nan; numbers pass through."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan
    if isinstance(x, (int, float, np.integer, np.floating)):
        return float(x)
    s = str(x).strip().replace("−", "-").replace("$", "").replace("€", "").replace(",", "").replace(" ", "")
    if s in ("", "—", "–", "-", "n/a", "na", "N/A"):
        return 0.0 if s in ("—", "–", "-") else np.nan
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        v = float(s)
    except ValueError:
        return np.nan
    return -v if neg else v


def _year(h) -> int | None:
    """Column header -> fiscal year: 2024, 'FY2024', 'FY24', 'Dec 31, 2024', datetime."""
    if hasattr(h, "year") and not isinstance(h, (int, float)):
        return int(h.year)
    s = str(h)
    m = re.search(r"(19|20)\d{2}", s)
    if m:
        return int(m.group(0))
    m = re.search(r"FY\s?'?(\d{2})\b", s, re.I)
    return 2000 + int(m.group(1)) if m else None


def _unit(texts) -> tuple[float, str]:
    for t in texts:
        low = str(t).lower()
        if "in" in low or "(" in low:
            for w, f in UNIT_WORDS.items():
                if w in low:
                    return f, w + "s"
    return 1.0, "units"


def read_sheet(df: pd.DataFrame, pos: dict | None = None) -> tuple[pd.DataFrame, float, str]:
    """One sheet (read with header=None) -> (rows = raw labels, cols = years ascending, values in
    the sheet's own unit), unit factor, unit name. Handles a title block, merged cells (blank labels
    carry nothing), labels in any of the first columns, and newest-first year order."""
    raw = df.copy()
    head_texts = raw.astype(str).values.ravel().tolist()[:60]
    factor, unit = _unit(head_texts)
    # header row = first row with 2+ cells that parse as years
    hdr = None
    for i in range(min(len(raw), 25)):
        ys = [_year(v) for v in raw.iloc[i] if not pd.isna(v)]
        if sum(y is not None for y in ys) >= 2:
            hdr = i
            break
    if hdr is None:
        raise ValueError("no row with at least two year headers")
    years = {j: _year(v) for j, v in enumerate(raw.iloc[hdr]) if not pd.isna(v) and _year(v)}
    label_col = min(years) - 1 if min(years) > 0 else 0
    # label = the right-most non-empty text cell left of the first year column
    rows = {}
    for i in range(hdr + 1, len(raw)):
        cells = raw.iloc[i]
        label = None
        for j in range(label_col, -1, -1):
            v = cells.iloc[j]
            if isinstance(v, str) and v.strip() and pd.isna(_num(v)):
                label = v.strip()
                break
        if not label:
            continue
        vals = {years[j]: _num(cells.iloc[j]) for j in years}
        if all(pd.isna(v) for v in vals.values()):
            continue   # section header ("ASSETS"), merged title row
        key, k = label, 2
        while key in rows:            # the same caption twice (e.g. "Other") stays two rows
            key, k = f"{label} ({k})", k + 1
        rows[key] = vals
        if pos is not None:   # where each value sits, to highlight it in the Excel output
            pos[key] = {"row": i, "cols": {y: j for j, y in years.items()}}
    out = pd.DataFrame(rows).T
    out = out[sorted(out.columns)]
    return out, factor, unit


def read_statement(path: str | Path) -> tuple[pd.DataFrame, dict]:
    """All sheets of an .xlsx (or one .csv) -> raw-label table in USD-units (unit factor applied)."""
    path = Path(path)
    sheets = (pd.read_excel(path, sheet_name=None, header=None) if path.suffix.lower() in (".xlsx", ".xlsm", ".xls")
              else {"csv": pd.read_csv(path, header=None)})
    parts, meta = [], {"file": path.name, "sheets": {}, "positions": {}}
    seen = set()
    for name, df in sheets.items():
        pos = {}
        try:
            t, factor, unit = read_sheet(df, pos)
        except ValueError:
            continue
        # the same caption on two sheets stays two rows ("Net income" in income and cash flow)
        ren = {lab: (f"{lab} [{name}]" if lab in seen else lab) for lab in t.index}
        t = t.rename(index=ren)
        seen.update(t.index)
        meta["positions"].update({ren[k]: {"sheet": name, **v} for k, v in pos.items()})
        meta["sheets"][name] = {"unit": unit, "factor": factor, "rows": len(t), "years": [int(c) for c in t.columns]}
        parts.append((t * factor).assign(_sheet=name))
    if not parts:
        raise ValueError(f"{path.name}: no statement sheet found")
    return pd.concat(parts), meta


# --------------------------------------------------------------------------- 2. normalise
def rule_map(label: str) -> str | None:
    low = re.sub(r"\s+", " ", re.sub(r"\(.*?\)|[:*]", "", label.lower())).strip()
    for pat, name in RULES:
        if re.search(pat, low):
            return name
    return None


LABEL_PROMPT = """Map each raw financial statement line item to exactly one name from this list:
{standard}. If no item fits, return "unmapped". Return JSON only:
{{"raw label": "standard_name"}}. Do not guess; use "unmapped" when unsure."""


def claude_map(labels: list[str]) -> dict:
    from . import llm
    if not labels:
        return {}
    out = llm.ask(LABEL_PROMPT.format(standard=json.dumps(STANDARD)), {"labels": labels}, as_json=True)
    return {k: (v if v in STANDARD else "unmapped") for k, v in out.items() if k in labels}


def build_mapping(raw: pd.DataFrame, use_claude: bool = True, known: dict | None = None) -> dict:
    """{raw label: {"standard": name|None, "by": "rule"|"claude"|"saved"|"none"}}. Each standard
    name is used once per sheet group: a second match is kept but marked duplicate."""
    known = known or {}
    m = {}
    for lab in raw.index:
        base = re.sub(r" \[[^\]]+\]$", "", re.sub(r" \(\d+\)$", "", lab))
        if lab in known:
            m[lab] = {"standard": known[lab], "by": "saved"}
        else:
            r = rule_map(base)
            m[lab] = {"standard": r, "by": "rule" if r else "none"}
    todo = [lab for lab, v in m.items() if v["by"] == "none"]
    if use_claude and todo:
        cm = claude_map(todo)
        for lab in todo:
            s = cm.get(lab, "unmapped")
            m[lab] = {"standard": None if s == "unmapped" else s, "by": "claude"}
    return m


def to_standard(raw: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, list[str]]:
    """Rows = standard names (first label that maps to each), cols = years. Returns notes on
    labels that mapped to a name already taken."""
    notes, rows = [], {}
    for lab in raw.index:
        s = mapping.get(lab, {}).get("standard")
        if not s:
            continue
        if s in rows:
            notes.append(f"'{lab}' also maps to {s}; kept the first row")
            continue
        rows[s] = raw.loc[lab].drop("_sheet", errors="ignore").astype(float)
    df = pd.DataFrame(rows).T
    return df[sorted(c for c in df.columns if c != "_sheet")], notes


# --------------------------------------------------------------------------- 3. checks
DEFAULT_CONFIG = {
    "balance_rel_tol": 0.005, "balance_abs_tol": 0.0, "balance_tol_file_units": 0.0,
    "yoy_threshold": {"default": 0.25},
    "materiality_share_of_assets": 0.0,
    "divergence_pts": 0.25, "cash_conversion_min": 0.5, "cash_conversion_years": 2,
    "equity_rollforward_rel_tol": None, "cash_tie_rel_tol": None,
    "ratio_change": {},
}


def _g(df, item, year):
    return df.loc[item, year] if item in df.index and year in df.columns and not pd.isna(df.loc[item, year]) else None


def run_checks(df: pd.DataFrame, cfg: dict | None = None, unit: float = 1.0) -> list[dict]:
    """All code checks. ``df``: rows = standard items, cols = years (ascending), absolute units.
    ``unit``: the file's unit (1e6 for "in millions"): a tolerance of a few printed units allows for
    rounding without hiding a 500-unit break, which a percentage tolerance would on a large company."""
    c = {**DEFAULT_CONFIG, **(cfg or {})}
    years = list(df.columns)
    flags = []
    run_checks.n_tests = 0   # tests evaluated: the denominator of the false-positive rate

    def test():
        run_checks.n_tests += 1

    def add(**f):
        flags.append({"id": f"F{len(flags) + 1:02d}", **f})

    def off(a, b):   # is a vs b outside tolerance?
        test()
        tol = max(c["balance_rel_tol"] * abs(a), c["balance_abs_tol"], c["balance_tol_file_units"] * unit)
        return abs(a - b) > tol

    # -- integrity: required lines present
    for item in REQUIRED:
        test()
        if item not in df.index or df.loc[item].isna().all():
            add(type="missing_line", item=item, year=None, detail=f"{item} not found in the statement")
    for y in years:
        ta, le = _g(df, "total_assets", y), _g(df, "total_liabilities_and_equity", y)
        tca, tnca = _g(df, "total_current_assets", y), _g(df, "total_non_current_assets", y)
        tl, te, tcl = _g(df, "total_liabilities", y), _g(df, "total_equity", y), _g(df, "total_current_liabilities", y)
        if ta is not None and le is not None and off(ta, le):
            add(type="balance_mismatch", item="total_assets", year=y, assets=ta, liab_equity=le, gap=ta - le)
        if ta is not None and tca is not None and tnca is not None and off(ta, tca + tnca):
            add(type="subtotal_mismatch", item="total_assets", year=y, detail="current + non-current assets", gap=tca + tnca - ta)
        if le is not None and tl is not None and te is not None and off(le, tl + te):
            add(type="subtotal_mismatch", item="total_liabilities_and_equity", year=y, detail="liabilities + equity", gap=tl + te - le)
        if ta is not None and tca is not None and (test() or tca > ta):
            add(type="subtotal_mismatch", item="total_current_assets", year=y, detail="current assets exceed total assets")
        if tl is not None and tcl is not None and (test() or tcl > tl):
            add(type="subtotal_mismatch", item="total_current_liabilities", year=y, detail="current liabilities exceed total liabilities")
        # -- signs
        for item in NONNEGATIVE:
            v = _g(df, item, y)
            test() if v is not None else None
            if v is not None and v < 0:
                add(type="sign_error", item=item, year=y, value=v)
        # -- cash flow closing cash vs balance sheet cash
        if c["cash_tie_rel_tol"] is not None:
            cf, bs = _g(df, "cash_end_of_period", y), _g(df, "cash", y)
            test() if cf is not None and bs is not None else None
            if cf is not None and bs is not None and abs(cf - bs) > c["cash_tie_rel_tol"] * max(abs(bs), 1):
                add(type="cash_tie", item="cash", year=y, cf_closing_cash=cf, bs_cash=bs, gap=cf - bs)
    # -- equity roll-forward: opening + net income - dividends - buybacks vs closing
    if c["equity_rollforward_rel_tol"] is not None:
        for p, y in zip(years[:-1], years[1:]):
            e0, e1, ni = _g(df, "total_equity", p), _g(df, "total_equity", y), _g(df, "net_income", y)
            if None in (e0, e1, ni):
                continue
            dv, bb = abs(_g(df, "dividends_paid", y) or 0), abs(_g(df, "share_repurchases", y) or 0)
            expected = e0 + ni - dv - bb
            test()
            scale = max(abs(e0), abs(_g(df, "total_assets", y) or 0) * 0.1, 1)
            if abs(e1 - expected) > c["equity_rollforward_rel_tol"] * scale:
                add(type="equity_rollforward", item="total_equity", year=y, opening=e0, closing=e1,
                    expected=expected, gap=e1 - expected)
    # -- year-on-year swings (per-item thresholds, materiality floor)
    th = c["yoy_threshold"]
    for item in df.index:
        lim = th.get(item, th["default"])
        if lim is None:
            continue
        for p, y in zip(years[:-1], years[1:]):
            a, b = _g(df, item, p), _g(df, item, y)
            if not a or b is None:
                continue
            ta = _g(df, "total_assets", y) or 0
            if c["materiality_share_of_assets"] and max(abs(a), abs(b)) < c["materiality_share_of_assets"] * ta:
                continue
            ch = b / a - 1
            test()
            if abs(ch) >= lim or np.sign(a) != np.sign(b):
                add(type="yoy_swing", item=item, year=y, prior=a, current=b, change_pct=round(ch * 100, 1))
    # -- cross-statement divergence
    pairs = [("receivables", "revenue"), ("inventories", "cogs")]
    for x, base in pairs:
        for p, y in zip(years[:-1], years[1:]):
            a, b, ra, rb = _g(df, x, p), _g(df, x, y), _g(df, base, p), _g(df, base, y)
            if not a or b is None or not ra or rb is None:
                continue
            gx, gb = b / a - 1, rb / ra - 1
            test()
            if gx - gb > c["divergence_pts"]:
                add(type="divergence", item=x, year=y, detail=f"{x} growth minus {base} growth",
                    item_growth_pct=round(gx * 100, 1), base_growth_pct=round(gb * 100, 1),
                    gap_pts=round((gx - gb) * 100, 1))
    # operating cash flow below net income for N straight years
    if "op_cash_flow" in df.index and "net_income" in df.index:
        run = 0
        for y in years:
            ocf, ni = _g(df, "op_cash_flow", y), _g(df, "net_income", y)
            test() if ocf is not None and ni else None
            if ocf is not None and ni and ni > 0 and ocf / ni < c["cash_conversion_min"]:
                run += 1
                if run >= c["cash_conversion_years"]:
                    add(type="divergence", item="op_cash_flow", year=y, detail="operating cash flow below net income",
                        cash_conversion=round(ocf / ni, 2), years_in_a_row=run)
            else:
                run = 0
    # -- ratio deterioration
    r = ratios(df)
    for name, lim in c["ratio_change"].items():
        if name not in r:
            continue
        for p, y in zip(years[:-1], years[1:]):
            a, b = r.loc[p, name], r.loc[y, name]
            if pd.isna(a) or pd.isna(b) or a == 0:
                continue
            ch = b / a - 1
            test()
            worse = ch < -lim if name in ("current_ratio", "cash_conversion") else ch > lim
            if worse:
                add(type="ratio_change", item=name, year=y, prior=round(a, 3), current=round(b, 3), change_pct=round(ch * 100, 1))
    return flags


def ratios(df: pd.DataFrame) -> pd.DataFrame:
    g = lambda k: df.loc[k] if k in df.index else pd.Series(np.nan, index=df.columns)
    r = pd.DataFrame(index=df.columns)
    r["current_ratio"] = g("total_current_assets") / g("total_current_liabilities")
    r["debt_to_equity"] = g("borrowings") / g("total_equity")
    r["dso_days"] = g("receivables") / g("revenue") * 365
    r["dio_days"] = g("inventories") / g("cogs") * 365
    r["gross_margin"] = 1 - g("cogs") / g("revenue")
    r["operating_margin"] = g("operating_income") / g("revenue")
    r["cash_conversion"] = g("op_cash_flow") / g("net_income")
    return r.replace([np.inf, -np.inf], np.nan)


# --------------------------------------------------------------------------- 4. error injection
ERROR_TYPES = ["balance_break", "receivables_inflate", "sign_flip", "drop_subtotal", "debt_spike"]


def inject(df: pd.DataFrame, kind: str, year: int, item: str | None = None, unit: float = 1.0) -> tuple[pd.DataFrame, dict]:
    """One known error on a standardised table. ``unit`` = the file's unit (500 'in the file')."""
    d = df.copy()
    if kind == "balance_break":
        item = item or "total_assets"
        d.loc[item, year] += 500 * unit
    elif kind == "receivables_inflate":
        item = "receivables"
        d.loc[item, year] *= 1.40
    elif kind == "sign_flip":
        d.loc[item, year] *= -1
    elif kind == "drop_subtotal":
        d = d.drop(index=item)
        year = None
    elif kind == "debt_spike":
        item = "borrowings"
        d.loc[item, year] *= 1.70
    else:
        raise ValueError(kind)
    return d, {"kind": kind, "item": item, "year": year}


DETECTS = {   # which flags count as catching an injected error (same item / identity, same year)
    "balance_break": lambda e, f: f["type"] in ("balance_mismatch", "subtotal_mismatch") and f["year"] == e["year"],
    # an error in year t shows as a jump in t or, for the first year, as a fall in t+1
    "receivables_inflate": lambda e, f: f["item"] == "receivables" and f["type"] in ("yoy_swing", "divergence") and f["year"] in (e["year"], e["year"] + 1),
    "sign_flip": lambda e, f: f["item"] == e["item"] and f["type"] in ("sign_error", "yoy_swing") and f["year"] == e["year"],
    "drop_subtotal": lambda e, f: f["type"] == "missing_line" and f["item"] == e["item"],
    "debt_spike": lambda e, f: f["item"] in ("borrowings", "debt_to_equity") and f["type"] in ("yoy_swing", "ratio_change") and f["year"] in (e["year"], e["year"] + 1),
}


def plan_errors(df: pd.DataFrame, seed: int) -> list[dict]:
    """Ten errors: each of the five types twice, on different items/years (fixed seed)."""
    rng = np.random.default_rng(seed)
    years = list(df.columns)
    later = years[1:]
    plan = []
    for kind in ERROR_TYPES:
        if kind == "drop_subtotal":
            opts = [s for s in ["total_current_assets", "total_current_liabilities", "total_equity"] if s in df.index]
            for s in rng.choice(opts, size=2, replace=False):
                plan.append({"kind": kind, "item": str(s), "year": None})
        elif kind == "sign_flip":
            opts = [s for s in ["inventories", "ppe", "payables", "cogs", "intangibles"]
                    if s in df.index and df.loc[s].notna().any() and (df.loc[s].fillna(0) != 0).any()]
            for s in rng.choice(opts, size=2, replace=False):
                ok = [y for y in years if pd.notna(df.loc[s, y]) and df.loc[s, y] != 0]
                plan.append({"kind": kind, "item": str(s), "year": int(rng.choice(ok))})
        else:
            item = {"balance_break": "total_assets", "receivables_inflate": "receivables", "debt_spike": "borrowings"}[kind]
            ok = [y for y in years if item in df.index and pd.notna(df.loc[item, y]) and df.loc[item, y] != 0]
            if kind == "balance_break":
                ys = rng.choice(ok, size=2, replace=False)
            else:   # first and last year: the same error in two adjacent years would cancel out in growth
                ys = [ok[0], ok[-1]]
            for y in ys:
                plan.append({"kind": kind, "item": item, "year": int(y)})
    return plan


def evaluate(flags_clean: list[dict], cases: list[tuple[dict, list[dict]]]) -> dict:
    """``cases``: (error, flags on the file with only that error). Detection = a matching flag
    that is not already raised on the clean file."""
    key = lambda f: (f["type"], f["item"], f["year"])
    clean = {key(f) for f in flags_clean}
    hits = []
    for e, fl in cases:
        new = [f for f in fl if key(f) not in clean]
        hits.append(any(DETECTS[e["kind"]](e, f) for f in new))
    return {"errors": len(cases), "detected": int(sum(hits)), "hits": hits, "clean_flags": len(flags_clean)}
