import json
from pathlib import Path

import pytest

pytest.importorskip("cvxpy")
from qfp import rebalance as rb  # noqa: E402
from qfp import rebalance_llm as llm  # noqa: E402

P7 = Path(__file__).resolve().parents[1] / "projects" / "07_portfolio_rebalancer"


@pytest.fixture(scope="module")
def book():
    return rb.load_book(P7 / "portfolio.json", P7 / "data" / "securities.csv", P7 / "data" / "prices.csv")


@pytest.fixture(scope="module")
def rm(book):
    return rb.risk_model(book)


def spec_of(name):
    return llm.optimiser_spec(json.loads((P7 / "requests" / f"{name}.json").read_text())["reference_spec"])


def test_weights_sum_to_one(book):
    assert abs(rb.weights(book).sum() - 1) < 1e-12
    assert abs(book.benchmark.sum() - 1) < 1e-12


def test_benchmark_metrics(book, rm):
    m = rb.metrics(book, rm, book.benchmark)
    assert m["tracking_error_vs_benchmark"] == pytest.approx(0, abs=1e-12)
    assert 0 < m["volatility"] < 0.3


def test_feasible_request_meets_every_constraint(book, rm):
    p = rb.propose(book, rm, spec_of("01_trim_tech"))
    assert p["feasible"] and p["all_constraints_satisfied"]
    for t in p["proposed_trades"]:
        assert t["notional_usd"] == pytest.approx(t["share_count"] * book.last[t["ticker"]], abs=0.01)
        assert not (t["ticker"] == "AAPL" and t["action"] == "SELL")
    assert p["weights"]["post"]["XOM"] == 0
    assert abs(sum(p["weights"]["post"].values()) - 1) < 1e-9


def test_tax_lots_match_trades(book, rm):
    p = rb.propose(book, rm, spec_of("01_trim_tech"))
    lots = p["tax_impact_estimate"]["lots"]
    for t in p["proposed_trades"]:
        sold = sum(l["shares_sold"] for l in lots if l["ticker"] == t["ticker"])
        assert sold == (t["share_count"] if t["action"] == "SELL" else 0)
    gain = sum(l["realized_gain_usd"] for l in lots)
    assert gain == pytest.approx(p["tax_impact_estimate"]["net_realized_gain_usd"], abs=0.05)
    assert gain <= 450_000


def test_infeasible_request_returns_relaxations(book, rm):
    p = rb.propose(book, rm, spec_of("02_crash_proof"))
    assert not p["feasible"]
    opts = p["constraint_relaxation_proposal"]["options"]
    assert opts
    for o in opts:
        assert o["result_if_relaxed"]["all_constraints_satisfied"]


def test_single_relaxation_is_minimal(book, rm):
    spec = {"max_single_stock_weight": 0.08, "no_sell": ["NVDA"]}   # NVDA is ~19%: impossible
    p = rb.propose(book, rm, spec)
    opts = p["constraint_relaxation_proposal"]["options"]
    cap = next(o for o in opts if o["changes"][0]["constraint"] == "max_single_stock_weight")
    assert cap["changes"][0]["to"] == pytest.approx(rb.weights(book)["NVDA"], abs=0.006)
    assert any(o["changes"][0]["constraint"] == "no_sell.NVDA" for o in opts)


def test_validate_spec_catches_mistakes(book):
    errs = llm.validate_spec({"no_sell": ["APPLE"], "max_single_stock_weight": 8, "sector_caps": {"Tech": .2}}, book)
    assert len(errs) == 3
    assert llm.validate_spec(spec_of("01_trim_tech"), book) == []


def test_unsupported_numbers(book, rm):
    p = rb.propose(book, rm, spec_of("01_trim_tech"))
    v = p["pre_post_metrics"]["volatility"]
    ok = f"Volatility falls from {v['pre']:.1%} to {v['post']:.1%}."
    assert llm.unsupported_numbers(ok, p) == []
    assert llm.unsupported_numbers("This will earn 23.7% a year.", p) == ["23.7%"]
