"""Tests for Project 8: forensic ratios, quote and number checks, SEC text helpers."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qfp import forensic as fx
from qfp import forensic_llm as fl
from qfp import sec_data as sd

DEMO = Path(__file__).resolve().parents[1] / "projects" / "08_forensic_fraud_detector"


def steady(years=(2015, 2016, 2017), g=0.0):
    rows = []
    for i, y in enumerate(years):
        k = (1 + g) ** i
        rows.append(dict(year=y, revenue=1000 * k, cogs=600 * k, sga=150 * k, depreciation=30 * k, ebit=220 * k,
                         net_income=150 * k, cfo=150 * k, receivables=100 * k, inventory=80 * k, payables=60 * k,
                         current_assets=400 * k, ppe=300 * k, securities=0, total_assets=1000 * k,
                         current_liabilities=200 * k, long_term_debt=200 * k, total_liabilities=500 * k,
                         retained_earnings=300 * k, equity_book=500 * k))
    return pd.DataFrame(rows).set_index("year")


def test_steady_company_m_score_is_the_constant_plus_coefficients():
    r = fx.ratios(steady())
    for k in ("DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI"):
        assert r.loc[2016, k] == pytest.approx(1.0)
    assert r.loc[2016, "TATA"] == pytest.approx(0.0)
    expected = sum(v for k, v in fx.BENEISH_COEF.items() if k != "TATA")
    assert r.loc[2016, "m_score"] == pytest.approx(expected)          # -2.48
    assert not r.loc[2016, "m_flag"]
    assert fx.beneish_contributions(r).loc[2016].abs().max() == pytest.approx(0, abs=1e-12)


def test_working_capital_days_and_cash_conversion():
    r = fx.ratios(steady())
    assert r.loc[2015, "dso"] == pytest.approx(100 / 1000 * 365)
    assert r.loc[2015, "dio"] == pytest.approx(80 / 600 * 365)
    assert r.loc[2015, "dpo"] == pytest.approx(60 / 600 * 365)
    assert r.loc[2015, "cash_conversion"] == pytest.approx(1.0)


def test_receivables_ballooning_raises_dsri_and_m_score():
    f = steady()
    f.loc[2017, "receivables"] = 200            # DSO doubles
    f.loc[2017, "cfo"] = 50                     # profit not backed by cash
    r = fx.ratios(f)
    assert r.loc[2017, "DSRI"] == pytest.approx(2.0)
    assert r.loc[2017, "m_score"] > fx.BENEISH_THRESHOLD
    rules = set(fx.red_flags(r).query("year == 2017")["rule"])
    assert {"dso_jump", "weak_cash_conversion", "m_score_above_threshold"} <= rules


def test_altman_models_and_zones():
    f = steady()
    r = fx.ratios(f, "Z")                       # no market cap -> Z' with book equity
    assert r["altman_model"].iloc[0] == "Z'"
    x = (0.2, 0.3, 0.22, 1.0, 1.0)
    assert r.loc[2015, "altman_z"] == pytest.approx(0.717 * x[0] + 0.847 * x[1] + 3.107 * x[2] + 0.42 * x[3] + 0.998 * x[4])
    f["market_cap"] = 1500.0
    assert fx.ratios(f, "Z")["altman_model"].iloc[0] == "Z"
    assert fx.ratios(f, "Z''")["altman_zone"].iloc[0] == "safe"


def test_check_quote_exact_near_and_missing():
    text = "Our business model continues to generate\nstrong cash flows. Collections are fully on track."
    assert fl.check_quote("continues to generate strong cash flows", text)["status"] == "exact"
    assert fl.check_quote("Collections are fully on-track", text)["status"] == "near"
    assert fl.check_quote("receivables are of the highest quality", text)["status"] == "not_found"
    assert fl.check_quote("“strong cash flows.”", text)["status"] == "exact"


def test_unsupported_numbers_is_metric_aware():
    pj = {"years": {"2016": {"dso": 70.0, "cash_conversion": 0.92}, "2018": {"dso": 151.0, "cash_conversion": 0.38}}}
    assert fl.unsupported_numbers("DSO rose from 70 days (2016) to 151 days (2018), +116%", pj) == []
    assert fl.unsupported_numbers("DSO rose to 137 days", pj) == ["137"]
    assert fl.unsupported_numbers("cash conversion fell to 0.27", pj) == ["0.27"]


def test_verify_marks_invented_quote_and_bad_pattern():
    pj = {"years": {"2017": {"dso": 50.0}, "2018": {"dso": 92.0}}}
    src = [{"id": "call", "text": "Channel inventory is clean and at healthy levels."}]
    ans = {"composite_risk_score": 7, "gaps": [
        {"gap_id": "a", "metric_trend": "DSO 50 to 92 days", "severity_score": 7, "fraud_pattern_match": "channel_stuffing",
         "contradictory_management_claim": {"quote": "Channel inventory is clean", "source_id": "call"}},
        {"gap_id": "b", "metric_trend": "DSO 50 to 92 days", "severity_score": 12, "fraud_pattern_match": "magic",
         "contradictory_management_claim": {"quote": "We never offered extended terms", "source_id": "call"}}]}
    v = fl.verify(ans, pj, src)
    assert v["gaps"][0]["checks"]["passed"]
    probs = " ".join(v["gaps"][1]["checks"]["problems"])
    assert "quote not found" in probs and "unknown pattern" in probs and "severity" in probs
    assert v["verification"] == {"gaps": 2, "passed": 1, "composite_in_range": True}


def test_demo_reference_outputs_pass_all_checks():
    fin = pd.read_csv(DEMO / "data" / "demo_line_items.csv")
    models = {"HVP": "Z''", "BRTA": "Z", "NGF": "Z"}
    for co, model in models.items():
        r = fx.ratios(fin[fin.company == co].drop(columns="company").set_index("year"), model).iloc[1:]
        pj = fx.to_llm_panel(r)
        src = json.loads((DEMO / "demo_text" / f"{co}.json").read_text())
        ans = json.loads((DEMO / "reference" / f"{co}_reference_output.json").read_text())
        v = fl.verify(ans, pj, src)
        assert v["verification"]["passed"] == v["verification"]["gaps"], co


def test_sec_helpers():
    assert sd._fiscal_year(pd.Timestamp("2016-01-31")) == 2015
    assert sd._fiscal_year(pd.Timestamp("2016-12-31")) == 2016
    raw = ("<p>Item 7. Management's Discussion and Analysis ..... 30</p><p>Item 8. Financial Statements ... 50</p>"
           + "<p>filler</p>" * 50 + "<p>ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS</p><p>Revenue grew strongly. "
           + "x" * 300 + "</p><p>Item 7A. Quantitative and Qualitative Disclosures</p>")
    body = sd.extract_item7(sd.html_to_text(raw))
    assert "Revenue grew strongly" in body and "Quantitative" not in body


def test_numbers_from_a_variant_panel_count_as_supported():
    main = {"years": {"2015": {"dso": 210.0}, "2016": {"dso": 211.0}}}
    text = "Trade-only DSO rose from 43.0 days (2015) to 67.5 days (2016)"
    assert fl.unsupported_numbers(text, main) == ["43.0", "67.5"]
    main["variants"] = {"like_for_like": {"years": {"2015": {"dso": 43.0}, "2016": {"dso": 67.5}}}}
    assert fl.unsupported_numbers(text, main) == []
    assert fl.unsupported_numbers("DSO 150.0 days (2016)", main) == ["150.0"]   # still checked


def _wirecard():
    import importlib.util
    spec = importlib.util.spec_from_file_location("wirecard", DEMO / "wirecard.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_management_report_runs_from_its_first_header_to_the_balance_sheet():
    wc = _wirecard()
    pages = {1: "Contents\nMANAGEMENT REPORT 40", 19: "Chapter opener without header",
             20: "MANAGEMENT REPORT I. FOUNDATIONS\nWe grew.", 21: "MANAGEMENT REPORT III. RISKS\nRisks.",
             22: "Consolidated balance sheet – assets\nin kEUR", 23: "Notes: management report mentioned"}
    text = "\n\n".join(f"[page {p}]\n{t}" for p, t in pages.items())
    mr = wc.management_report(text)
    assert "[page 19]" in mr and "We grew." in mr and "Risks." in mr
    assert "Contents" not in mr and "Consolidated balance sheet" not in mr and "Notes:" not in mr


def test_wirecard_line_items_have_a_source_row_per_cell():
    li = pd.read_csv(DEMO / "data" / "wirecard_line_items.csv").set_index("year")
    src = pd.read_csv(DEMO / "data" / "wirecard_line_items_sources.csv")
    summed = src.groupby(["year", "item"])["value"].sum()
    for y, row in li.iterrows():
        for item, v in row.dropna().items():
            assert summed[(y, item)] == pytest.approx(v, abs=1e-6), (y, item)
    # balance sheets add up: liabilities + equity = total assets (EUR m, rounding)
    assert ((li["total_liabilities"] + li["equity_book"] - li["total_assets"]).abs() < 0.2).all()


def test_weak_cash_conversion_does_not_fire_on_a_loss_with_positive_cash_flow():
    f = steady((2015, 2016))
    f.loc[2016, "net_income"], f.loc[2016, "cfo"] = -100.0, 200.0     # loss year, cash still came in
    assert "weak_cash_conversion" not in set(fx.red_flags(fx.ratios(f))["rule"])
    f.loc[2016, "net_income"], f.loc[2016, "cfo"] = 150.0, 50.0       # profit not backed by cash
    assert "weak_cash_conversion" in set(fx.red_flags(fx.ratios(f))["rule"])


def test_no_cogs_gives_a_neutral_gmi_and_missing_debt_counts_as_none():
    f = steady(g=0.1).drop(columns=["cogs", "long_term_debt"])
    r = fx.ratios(f)
    assert r["GMI"].iloc[1:].eq(1.0).all() and r["m_score"].iloc[1:].notna().all()


def _facts(**tags):
    """Minimal SEC company-facts JSON: tag -> list of (end, val, filed[, start])."""
    def row(t):
        d = {"end": t[0], "val": t[1], "filed": t[2], "form": "10-K", "accn": t[2]}
        if len(t) > 3:
            d["start"] = t[3]
        return d
    return {"facts": {"us-gaap": {k: {"units": {"USD": [row(t) for t in v]}} for k, v in tags.items()}}}


def test_sec_loader_merges_tags_across_years_and_takes_the_total_revenue(monkeypatch):
    facts = _facts(SalesRevenueNet=[("2014-12-31", 90, "2015-02-01", "2014-01-01")],
                   SalesRevenueGoodsNet=[("2014-12-31", 100, "2015-02-01", "2014-01-01")],
                   RevenueFromContractWithCustomerExcludingAssessedTax=[("2018-12-31", 300, "2019-02-01", "2018-01-01")],
                   Assets=[("2014-12-31", 1000, "2015-02-01"), ("2018-12-31", 1500, "2019-02-01"),
                           ("2014-12-31", 1100, "2016-02-01")],
                   IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest=[
                       ("2018-12-31", 40, "2019-02-01", "2018-01-01")],
                   InterestExpense=[("2018-12-31", 5, "2019-02-01", "2018-01-01")])
    monkeypatch.setattr(sd, "company_facts", lambda cik: facts)
    fin = sd.annual_line_items(1)
    assert fin.loc[2014, "revenue"] == 100 and fin.loc[2018, "revenue"] == 300   # both tags used, total taken
    assert fin.loc[2014, "total_assets"] == 1000                                   # as first reported
    assert fin.loc[2018, "ebit"] == 45                                             # pre-tax + interest fallback
    rs = sd.restatements(1)
    assert list(rs["item"]) == ["total_assets"] and rs["change"].iloc[0] == pytest.approx(0.1)
