"""Tests for Project 9 (investment memo): valuation maths, 10-K sections, citation checks. No network."""
import pandas as pd
import pytest

from qfp import memo as mm
from qfp import sec_data as sd


def test_dcf_matches_a_hand_calculation():
    # 1 year, FCF 100 -> 110, terminal 2%, WACC 10%: (110 + 110*1.02/0.08) / 1.1 = 1375; minus net debt 75
    assert mm.dcf_per_share(100, 0.10, 0.02, 0.10, net_debt=75, shares=10, years=1) == pytest.approx(130.0)
    with pytest.raises(ValueError):
        mm.dcf_per_share(100, 0.1, 0.05, 0.05, 0, 1)


def test_reverse_dcf_recovers_the_growth_that_set_the_price():
    p = mm.dcf_per_share(1000, 0.12, 0.025, 0.09, net_debt=500, shares=100)
    assert mm.implied_growth(p, 1000, 500, 100, 0.09) == pytest.approx(0.12, abs=1e-6)


def test_scenarios_and_sensitivity_are_ordered():
    sc = mm.scenarios(0.10, 0.09)
    vals = [mm.dcf_per_share(100, net_debt=0, shares=1, **sc[k]) for k in ("bear", "base", "bull")]
    assert vals[0] < vals[1] < vals[2]
    sens = mm.sensitivity(100, 0, 1, 0.10, 0.09)
    assert sens.shape == (5, 5)
    assert (sens.diff(axis=1).iloc[:, 1:] > 0).all().all()     # more growth, more value
    assert (sens.diff(axis=0).iloc[1:] < 0).all().all()         # higher WACC, less value


def test_wacc_and_beta_adjustment():
    assert mm.adjusted_beta(1.0) == pytest.approx(1.0) and mm.adjusted_beta(2.5) == pytest.approx(2.0)
    w = mm.wacc(0.05, 1.0, market_cap=900, debt=100)
    assert w["cost_of_equity"] == pytest.approx(0.10)
    assert w["wacc"] == pytest.approx(0.9 * 0.10 + 0.1 * 0.06 * 0.79)


def test_peer_multiples_and_implied_prices():
    peers = [{"ticker": t, "fiscal_year_end": "2025-12-31", "revenue": 100, "net_income": ni, "net_debt": 0,
              "market_cap": mc} for t, ni, mc in [("A", 10, 200), ("B", 5, 400), ("C", -1, 300)]]
    c = mm.peer_multiples(peers)
    assert c["stats"]["ev_sales"]["median"] == 3.0 and c["stats"]["pe"]["n"] == 2      # loss-maker has no P/E
    ip = mm.implied_prices(c["stats"], revenue=50, net_income=5, net_debt=10, shares=10)
    assert ip["ev_sales"]["median"] == pytest.approx((3.0 * 50 - 10) / 10)


def test_normalised_fcf_ignores_one_off_year():
    t = pd.DataFrame({"fcf_margin_pct": [20, 21, 22, 5, 20], "revenue": [100, 100, 100, 100, 200]})
    assert mm.normalised_fcf(t) == pytest.approx(40.0)


def test_10k_items_skip_table_of_contents_and_cross_references():
    text = ("Item 1. Business 4\nItem 1A. Risk Factors 12\nItem 1B. Unresolved 30\nItem 7. MD&A 40\nItem 8. FS 60\n"
            "Item 1. Business\nWe make chips. See Item 1A. Risk Factors for more.\n"
            "ITEM 1A. RIS K FACTORS\nDemand may fall.\nItem 1B. Unresolved Staff Comments\nNone.\n"
            "Item 7\nRevenue grew.\nItem 7A. Market risk\n")
    get = lambda k: sd.extract_item(text, *sd.TENK_ITEMS[k])
    assert "We make chips" in get("business") and "Demand may fall" not in get("business")
    assert get("risk_factors").startswith("ITEM 1A") and "Demand may fall" in get("risk_factors")
    assert "Revenue grew" in get("mdna")


def test_citation_check_resolves_paths_units_and_peer_rows():
    inputs = {"COMPANY_DATA": {"revenue": {"FY2026": 215938.0}, "market": {"market_cap_musd": 3111099.3}},
              "VALUATION": {"peer_table": [{"ticker": "AMD", "pe": 162.2}],
                            "sensitivity_value_per_share": {"12.4%": {"24.0%": 94.45}}}}
    memo = ("Revenue was $215,938M [COMPANY_DATA.revenue FY2026], or $215.9 billion [COMPANY_DATA.revenue FY2026].\n"
            "AMD trades at 162.2x [VALUATION.peer_table AMD.pe]; best cell $94.45 [VALUATION.sensitivity_value_per_share 12.4%/24.0%].\n"
            "Revenue was $999M [COMPANY_DATA.revenue FY2026]. Made up [COMPANY_DATA.ebitda FY2026].")
    st = [c["status"] for c in mm.check_citations(memo, inputs)]
    assert st == ["ok", "ok", "ok", "ok", "mismatch", "unresolved"]


def test_find_in_10k_and_structure():
    assert mm.find_in_10k(130497.0, "Revenue $ 130,497 $ 60,922") == "130,497"
    assert mm.find_in_10k(130497.0, "Revenue $ 1,130,497") is None
    memo = "\n".join(f"## {s}\ntext" for s in mm.SECTIONS).replace("## Draft view\ntext", "## Draft view: **Hold**\nHold.")
    st = mm.structure(memo)
    assert st["sections_ok"] and st["draft_view"] == "Hold"
