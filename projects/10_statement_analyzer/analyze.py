"""Financial statement analyzer.

    python analyze.py data/clean/halden_FY24.xlsx            # asks you to confirm the label mapping
    python analyze.py company.xlsx --yes                     # accept the mapping (batch runs)
    python analyze.py company.xlsx --no-llm                  # code checks only, no Claude
    python analyze.py company.xlsx --config thresholds.json  # thresholds (default: tuned)

Steps: read every sheet -> map labels to a standard list (rules, then Claude for the rest) ->
show the mapping -> checks in code (integrity, year-on-year, ratios, divergence) -> flags JSON ->
Claude interprets the flags (never finds them) -> terminal report + highlighted Excel copy.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from qfp import llm, statements as st  # noqa: E402

CACHE = HERE / "data" / "label_mapping.json"     # mappings a person has confirmed
OUT = HERE / "outputs"
SYSTEM_B = (HERE / "prompts" / "interpretation.md").read_text() + (HERE / "prompts" / "output_shape.md").read_text()


def load_cache() -> dict:
    return json.loads(CACHE.read_text()) if CACHE.exists() else {}


def label_key(lab: str) -> str:
    return re.sub(r" \[[^\]]+\]$", "", re.sub(r" \(\d+\)$", "", lab))


def mapping_for(raw: pd.DataFrame, use_claude: bool, yes: bool, console=None) -> tuple[dict, dict]:
    cache = load_cache()
    known = {lab: cache[label_key(lab)] for lab in raw.index if label_key(lab) in cache}
    m = st.build_mapping(raw, use_claude=use_claude, known=known)
    stats = {k: sum(v["by"] == k for v in m.values()) for k in ("rule", "saved", "claude", "none")}
    if console is not None:
        from rich.table import Table
        t = Table(title="Label mapping (check before the checks run)", show_lines=False)
        for col in ("Raw label", "Standard item", "Mapped by"):
            t.add_column(col)
        for lab, v in m.items():
            style = "yellow" if v["by"] == "claude" else ("red" if not v["standard"] else "")
            t.add_row(lab, v["standard"] or "unmapped", v["by"], style=style)
        console.print(t)
        if not yes and stats["claude"]:
            ans = console.input("[bold]Accept this mapping?[/] [y/N] ").strip().lower()
            if ans != "y":
                raise SystemExit("Mapping not confirmed: edit data/label_mapping.json and run again.")
    # confirmed: remember Claude's (and rule) mappings so the same caption is not asked again
    if stats["claude"]:
        cache.update({label_key(lab): v["standard"] for lab, v in m.items() if v["by"] == "claude"})
        CACHE.write_text(json.dumps(dict(sorted(cache.items())), indent=1))
    return m, stats


def analyse(path: Path, cfg: dict, use_claude: bool = True, yes: bool = True, console=None):
    raw, meta = st.read_statement(path)
    m, stats = mapping_for(raw, use_claude, yes, console)
    df, notes = st.to_standard(raw, m)
    unit = min(v["factor"] for v in meta["sheets"].values())
    flags = st.run_checks(df, cfg, unit)
    r = st.ratios(df)
    return {"raw": raw, "meta": meta, "unit": unit, "mapping": m, "mapping_stats": stats, "notes": notes, "data": df,
            "flags": flags, "n_tests": st.run_checks.n_tests, "ratios": r}


def interpret(res: dict) -> dict:
    """Prompt B: Claude explains the flags. Code then checks it added no numbers and covered every flag."""
    payload = {"FLAGS": res["flags"],
               "RATIOS": json.loads(res["ratios"].round(3).to_json(orient="index"))}
    ans = llm.ask(SYSTEM_B, payload, as_json=True)
    text = json.dumps(ans)
    ids = {f["id"] for f in res["flags"]}
    got = {g.get("flag_ref") for g in ans.get("flags", [])}
    ans["_checks"] = {"flags_covered": f"{len(ids & got)}/{len(ids)}", "unknown_refs": sorted(got - ids - {None}),
                      "numbers_not_in_input": llm.check_numbers(text, payload),
                      "balance_flags_high": all(g.get("severity") == "high" for g in ans.get("flags", [])
                                                if any(f["id"] == g.get("flag_ref") and f["type"] == "balance_mismatch"
                                                       for f in res["flags"]))}
    return ans


# --------------------------------------------------------------------------- output
COLOURS = {"high": "red", "medium": "yellow", "low": "cyan"}
TYPE_SEVERITY = {"balance_mismatch": "high", "subtotal_mismatch": "high", "missing_line": "high", "sign_error": "high",
                 "cash_tie": "medium", "equity_rollforward": "medium", "divergence": "medium", "yoy_swing": "low",
                 "ratio_change": "low"}


def report(console, res: dict, ans: dict | None):
    from rich.panel import Panel
    from rich.table import Table
    d, meta = res["data"], res["meta"]
    units = ", ".join(sorted({v["unit"] for v in meta["sheets"].values()}))
    console.print(Panel(f"[bold]{meta['file']}[/]  ·  years {', '.join(map(str, d.columns))}  ·  file units: {units}  ·  "
                        f"{len(res['flags'])} flags from {res['n_tests']} checks  ·  labels: "
                        f"{res['mapping_stats']['rule']} by rule, {res['mapping_stats']['claude']} by Claude, "
                        f"{res['mapping_stats']['saved']} saved, {res['mapping_stats']['none']} unmapped",
                        title="Statement analyzer"))
    byref = {g["flag_ref"]: g for g in (ans or {}).get("flags", [])}
    t = Table(title="Flags (found by code)")
    for col in ("ID", "Type", "Item", "Year", "Detail", "Severity", "Question for management"):
        t.add_column(col, overflow="fold")
    for f in res["flags"]:
        g = byref.get(f["id"], {})
        sev = g.get("severity", TYPE_SEVERITY.get(f["type"], "low"))
        det = {k: v for k, v in f.items() if k not in ("id", "type", "item", "year")}
        det_s = ", ".join(f"{k}={v:,.1f}" if isinstance(v, float) else f"{k}={v}" for k, v in det.items())
        t.add_row(f["id"], f["type"], f["item"], str(f["year"] or ""), det_s, f"[{COLOURS[sev]}]{sev}[/]",
                  g.get("follow_up_question", ""))
    console.print(t)
    rt = Table(title="Ratios")
    rt.add_column("Ratio")
    for y in res["ratios"].index:
        rt.add_column(str(y), justify="right")
    for c in res["ratios"].columns:
        rt.add_row(c, *[("" if pd.isna(v) else f"{v:,.2f}") for v in res["ratios"][c]])
    console.print(rt)
    if ans:
        console.print(Panel(ans.get("overall_assessment", ""), title="Overall assessment (Claude, from the flags)"))
        console.print("[bold]Top 3 priorities:[/] " + " | ".join(ans.get("top_3_priorities", [])))
        console.print(f"[dim]Checks on Claude's answer: {ans['_checks']}[/]")


def excel(path: Path, res: dict, ans: dict | None, out: Path):
    """Copy of the input with flagged cells filled (red = high, amber = medium, yellow = low),
    plus Flags and Ratios sheets."""
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill
    fills = {"high": "F4B6B6", "medium": "FFD8A8", "low": "FFF3B0"}
    wb = load_workbook(path)
    pos, m = res["meta"]["positions"], res["mapping"]
    by_std = {}
    for lab, v in m.items():
        if v["standard"] and v["standard"] not in by_std and lab in pos:
            by_std[v["standard"]] = pos[lab]
    byref = {g["flag_ref"]: g for g in (ans or {}).get("flags", [])}
    for f in res["flags"]:
        sev = byref.get(f["id"], {}).get("severity", TYPE_SEVERITY.get(f["type"], "low"))
        p = by_std.get(f["item"])
        if not p:
            continue
        ws = wb[p["sheet"]]
        cols = [p["cols"][f["year"]]] if f["year"] in p["cols"] else list(p["cols"].values())
        for col in cols:
            cell = ws.cell(p["row"] + 1, col + 1)
            cell.fill = PatternFill("solid", fgColor=fills[sev])
    fl = wb.create_sheet("Flags")
    fl.append(["id", "type", "item", "year", "detail", "severity", "plain English", "benign", "concerning", "question"])
    for f in res["flags"]:
        g = byref.get(f["id"], {})
        det = json.dumps({k: v for k, v in f.items() if k not in ("id", "type", "item", "year")})
        fl.append([f["id"], f["type"], f["item"], f["year"], det, g.get("severity", TYPE_SEVERITY.get(f["type"])),
                   g.get("plain_english", ""), "; ".join(g.get("plausible_benign_explanations", [])),
                   "; ".join(g.get("plausible_concerning_explanations", [])), g.get("follow_up_question", "")])
    ra = wb.create_sheet("Ratios")
    ra.append(["ratio", *[str(y) for y in res["ratios"].index]])
    for c in res["ratios"].columns:
        ra.append([c, *[None if pd.isna(v) else round(float(v), 4) for v in res["ratios"][c]]])
    if ans:
        sm = wb.create_sheet("Assessment")
        sm.append(["Overall assessment", ans.get("overall_assessment", "")])
        for i, p in enumerate(ans.get("top_3_priorities", []), 1):
            sm.append([f"Priority {i}", p])
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)


def main():
    from rich.console import Console
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--yes", action="store_true", help="accept the label mapping without asking")
    ap.add_argument("--no-llm", action="store_true", help="code checks only (no label fallback, no interpretation)")
    ap.add_argument("--config", default=str(HERE / "thresholds.json"))
    ap.add_argument("--save", help="also save the terminal report as text and SVG under this name in outputs/")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text()) if Path(a.config).exists() else {}
    console = Console(record=bool(a.save), width=160 if a.save else None)
    path = Path(a.path)
    res = analyse(path, cfg, use_claude=not a.no_llm, yes=a.yes, console=console)
    ans = None if a.no_llm or not res["flags"] else interpret(res)
    report(console, res, ans)
    stem = path.stem
    OUT.mkdir(exist_ok=True)
    (OUT / f"{stem}_flags.json").write_text(json.dumps({"file": path.name, "flags": res["flags"], "interpretation": ans,
                                                        "mapping": res["mapping"], "notes": res["notes"]},
                                                       indent=1, default=str))
    excel(path, res, ans, OUT / f"{stem}_annotated.xlsx")
    console.print(f"[dim]Wrote outputs/{stem}_flags.json and outputs/{stem}_annotated.xlsx[/]")
    if a.save:
        console.save_text(str(OUT / f"{a.save}.txt"), clear=False)
        console.save_svg(str(OUT / f"{a.save}.svg"), title=f"python analyze.py {path.name}")


if __name__ == "__main__":
    main()
