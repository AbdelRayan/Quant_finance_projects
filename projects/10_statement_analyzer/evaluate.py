"""Error-injection test: how many known errors does the analyzer catch, and how often does it
flag a clean file?

1. For each clean master in data/clean/, write data/injected/<name>_injected.xlsx with 10 known
   errors (the five types, each twice; fixed seed) and data/injected/<name>_errors.json.
2. Run the code checks (no Claude) on clean and injected files.
   Detection  = errors with a matching flag that is not already raised on the clean file.
   False positives = flags on the clean files (also as a share of all checks run).
3. Thresholds: "untuned" (the guide's defaults) vs "tuned" (grid search on the TRAIN files only),
   both reported on the held-out TEST files.

    python evaluate.py
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))
from qfp import statements as st  # noqa: E402
import analyze as an  # noqa: E402

CLEAN, INJ, OUT = HERE / "data" / "clean", HERE / "data" / "injected", HERE / "outputs"
TRAIN = ["halden_FY24", "aapl_FY26", "ko_FY25"]
TEST = ["wmt_FY26", "cat_FY25"]
SEED = 10

UNTUNED = {   # the guide's starting point: 0.5% balance tolerance, 25% swing on every item
    "balance_rel_tol": 0.005, "balance_abs_tol": 0.0, "yoy_threshold": {"default": 0.25},
    "materiality_share_of_assets": 0.0, "divergence_pts": 0.10, "cash_conversion_min": 0.8,
    "cash_conversion_years": 1, "equity_rollforward_rel_tol": 0.01, "cash_tie_rel_tol": 0.001,
    "ratio_change": {"debt_to_equity": 0.25, "current_ratio": 0.25, "dso_days": 0.25}}


def label_of(mapping: dict, item: str) -> str | None:
    for lab, v in mapping.items():
        if v["standard"] == item:
            return lab
    return None


def inject_file(src: Path, dst: Path, errors: list[dict]) -> list[dict]:
    """Apply each error to the Excel cells themselves (the parser and normaliser are tested too)."""
    raw, meta = st.read_statement(src)
    m, _ = an.mapping_for(raw, use_claude=False, yes=True)
    pos = meta["positions"]
    wb = load_workbook(src)
    done = []
    for e in errors:
        lab = label_of(m, e["item"])
        p = pos[lab]
        ws = wb[p["sheet"]]
        if e["kind"] == "drop_subtotal":   # the row disappears: label and values blanked
            for col in [0, 1, *p["cols"].values()]:
                ws.cell(p["row"] + 1, col + 1).value = None
        else:
            cell = ws.cell(p["row"] + 1, p["cols"][e["year"]] + 1)
            v = float(cell.value)
            cell.value = {"balance_break": v + 500, "receivables_inflate": round(v * 1.40, 1),
                          "sign_flip": -v, "debt_spike": round(v * 1.70, 1)}[e["kind"]]
        done.append({**e, "label": lab, "sheet": p["sheet"]})
    dst.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    return done


def build_injected() -> dict:
    keys = {}
    for i, f in enumerate(sorted(CLEAN.glob("*.xlsx"))):
        raw, _ = st.read_statement(f)
        m, _ = an.mapping_for(raw, use_claude=False, yes=True)
        df, _ = st.to_standard(raw, m)
        plan = st.plan_errors(df, SEED + i)
        done = inject_file(f, INJ / f"{f.stem}_injected.xlsx", plan)
        (INJ / f"{f.stem}_errors.json").write_text(json.dumps(done, indent=1))
        keys[f.stem] = done
    return keys


def score(stem: str, cfg: dict, keys: dict, cache: dict) -> dict:
    if stem not in cache:   # parse once per file
        cache[stem] = {k: an.analyse(p, {}, use_claude=False)
                       for k, p in (("clean", CLEAN / f"{stem}.xlsx"), ("inj", INJ / f"{stem}_injected.xlsx"))}
    c, j = cache[stem]["clean"], cache[stem]["inj"]
    clean_flags = st.run_checks(c["data"], cfg, c["unit"])
    n_tests = st.run_checks.n_tests
    inj_flags = st.run_checks(j["data"], cfg, j["unit"])
    key = lambda f: (f["type"], f["item"], f["year"])
    base = {key(f) for f in clean_flags}
    new = [f for f in inj_flags if key(f) not in base]
    hits = [any(st.DETECTS[e["kind"]](e, f) for f in new) for e in keys[stem]]
    matched = {key(f) for f in new for e in keys[stem] if st.DETECTS[e["kind"]](e, f)}
    return {"file": stem, "errors": len(hits), "detected": sum(hits), "clean_flags": len(clean_flags),
            "clean_tests": n_tests, "extra_flags_injected": len([f for f in new if key(f) not in matched]),
            "by_kind": pd.Series([e["kind"] for e, h in zip(keys[stem], hits) if h]).value_counts().to_dict(),
            "missed": [e for e, h in zip(keys[stem], hits) if not h]}


def total(rows: list[dict]) -> dict:
    e, d = sum(r["errors"] for r in rows), sum(r["detected"] for r in rows)
    cf, ct = sum(r["clean_flags"] for r in rows), sum(r["clean_tests"] for r in rows)
    return {"errors": e, "detected": d, "detection_rate": round(d / e, 3), "clean_flags": cf, "clean_tests": ct,
            "false_positive_rate": round(cf / ct, 3), "flags_per_clean_file": round(cf / len(rows), 1)}


def grid():
    for (rel, units), yoy, rec, debt, mat, div, rf, tie in itertools.product(
            [(0.005, 0), (0.001, 0), (0.0, 1.5), (0.0, 5)], [0.25, 0.35, 0.5, 0.75], [0.25, 0.30], [0.25, 0.30, 0.5],
            [0.0, 0.02, 0.05], [0.10, 0.20, 0.30], [None, 0.1, 0.2], [None, 0.01, 0.05]):
        yield {"balance_rel_tol": rel, "balance_abs_tol": 0.0, "balance_tol_file_units": units,
               "yoy_threshold": {"default": yoy, "receivables": rec, "borrowings": debt},
               "materiality_share_of_assets": mat, "divergence_pts": div, "cash_conversion_min": 0.5,
               "cash_conversion_years": 2, "equity_rollforward_rel_tol": rf, "cash_tie_rel_tol": tie,
               "ratio_change": {}}


def main():
    keys = build_injected()
    cache = {}
    # tune on TRAIN only: most errors caught, then fewest clean flags, then the loosest settings
    best, best_key = None, None
    for cfg in grid():
        rows = [score(s, cfg, keys, cache) for s in TRAIN]
        t = total(rows)
        k = (t["detected"], -t["clean_flags"])
        if best_key is None or k > best_key:
            best, best_key = cfg, k
    (HERE / "thresholds.json").write_text(json.dumps(best, indent=1))
    (HERE / "thresholds_untuned.json").write_text(json.dumps(UNTUNED, indent=1))
    res = {}
    for name, cfg in (("untuned", UNTUNED), ("tuned", best)):
        for split, files in (("train", TRAIN), ("test (held out)", TEST)):
            rows = [score(s, cfg, keys, cache) for s in files]
            res[(name, split)] = {"total": total(rows), "files": rows}
    tbl = pd.DataFrame([{"thresholds": n, "files": sp, **v["total"]} for (n, sp), v in res.items()])
    per_file = pd.DataFrame([{"thresholds": n, "split": sp, **{k: r[k] for k in ("file", "errors", "detected", "clean_flags",
                                                                                  "clean_tests", "extra_flags_injected")},
                              "missed": "; ".join(f"{m['kind']} {m['item']} {m['year'] or ''}" for m in r["missed"])}
                             for (n, sp), v in res.items() for r in v["files"]])
    OUT.mkdir(exist_ok=True)
    tbl.to_csv(OUT / "detection_table.csv", index=False)
    per_file.to_csv(OUT / "detection_by_file.csv", index=False)
    print(json.dumps(best, indent=1))
    print(tbl.to_string(index=False))
    print(per_file.to_string(index=False))


if __name__ == "__main__":
    main()
