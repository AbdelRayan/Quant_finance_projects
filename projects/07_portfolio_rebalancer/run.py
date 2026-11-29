"""Project 7: conversational portfolio rebalancer.

    python projects/07_portfolio_rebalancer/run.py                 # both demo requests, offline
    python projects/07_portfolio_rebalancer/run.py --llm           # Claude reads the request and writes the rationale
    python projects/07_portfolio_rebalancer/run.py --full-llm      # also the one-shot prompt, audited by code
    python projects/07_portfolio_rebalancer/run.py --live          # real Yahoo prices (on a machine with internet)
    python projects/07_portfolio_rebalancer/run.py --request "Keep tech under 25%"   # your own words (needs --llm)

Writes outputs/: portfolio_state.json and market_data.json (the prompt's two inputs),
<request>_proposal.json (the prompt's output), figures/, and portfolio_tracker.xlsx.
"""
import argparse
import json
from pathlib import Path

from qfp import rebalance as rb
from qfp import rebalance_llm as llm
from qfp import rebalance_viz as viz
from qfp import rebalance_excel as xl

HERE = Path(__file__).parent
OUT = HERE / "outputs"


def dump(obj, path):
    path.write_text(json.dumps(obj, indent=2, default=rb.to_jsonable) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--full-llm", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--request", default=None)
    ap.add_argument("--no-figures", action="store_true")
    a = ap.parse_args()

    prices = HERE / "data" / "prices.csv"
    if a.live:
        from qfp.data import fetch_prices
        pf = json.loads((HERE / "portfolio.json").read_text())
        tickers = sorted({l["ticker"] for l in pf["lots"]} | {pf["market_index"]})
        prices = fetch_prices(tickers, start="2023-01-01", refresh=True)
    book = rb.load_book(HERE / "portfolio.json", HERE / "data" / "securities.csv", prices)
    rm = rb.risk_model(book)
    OUT.mkdir(exist_ok=True)
    state, market = rb.portfolio_state(book, rm), rb.market_data(book, rm)
    dump(state, OUT / "portfolio_state.json")
    dump(market, OUT / "market_data.json")

    jobs = []
    if a.request:
        jobs.append(("custom", {"request": a.request, "reference_spec": None}))
    else:
        jobs += [(p.stem, json.loads(p.read_text())) for p in sorted((HERE / "requests").glob("*.json"))]

    for name, job in jobs:
        print(f"\n=== {name}: {job['request']}")
        spec = job["reference_spec"]
        if a.llm or spec is None:
            spec = llm.parse_request(job["request"], book, state)
            print("Claude's spec:", json.dumps(spec))
            if job["reference_spec"] is not None:
                ref = llm.optimiser_spec(job["reference_spec"])
                got = llm.optimiser_spec(spec)
                diff = {k: (ref.get(k), got.get(k)) for k in set(ref) | set(got) if ref.get(k) != got.get(k)}
                print("Differences from the reference spec:", diff or "none")
        errs = llm.validate_spec(spec, book)
        if errs:
            raise SystemExit(f"Spec problems: {errs}")
        prop = rb.propose(book, rm, llm.optimiser_spec(spec), job["request"])
        prop["assumptions"] = spec.get("assumptions", [])
        prop["not_expressible"] = spec.get("not_expressible", [])
        if a.llm and prop["feasible"]:
            prop = llm.write_rationale(prop)
            print("Numbers in the text not found in the proposal:", prop["unsupported_numbers"] or "none")
        dump(prop, OUT / f"{name}_proposal.json")
        if prop["feasible"]:
            for t in prop["proposed_trades"]:
                print(f"  {t['action']:4s} {t['share_count']:>6d} {t['ticker']:5s} ${t['notional_usd']:>11,.0f}  {t['rationale']}")
            print(" ", prop["one_paragraph_rationale"])
            print("  all constraints met:", prop["all_constraints_satisfied"])
        else:
            for o in prop["constraint_relaxation_proposal"]["options"]:
                print("  option:", o["description"], "->", o["result_if_relaxed"])
        if a.full_llm:
            one_shot = llm.full_llm_proposal(state, market, job["request"])
            audit = llm.audit_llm_proposal(one_shot, book, rm, llm.optimiser_spec(spec))
            dump({"llm_output": one_shot, "audit": audit}, OUT / f"{name}_one_shot_audit.json")
            print("  one-shot audit:", audit["arithmetic_problems"] or "arithmetic ok",
                  "| constraints really met:", audit["constraints_really_met"])
        if not a.no_figures:
            viz.all_figures(book, rm, prop, HERE / "figures" / name)
        if name.startswith("01") or name == "custom":
            xl.write_workbook(book, rm, prop, OUT / "portfolio_tracker.xlsx")


if __name__ == "__main__":
    main()
