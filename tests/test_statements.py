"""Tests for Project 10 (statement analyzer): parsing, label rules, checks, error injection. No network."""
import numpy as np
import pandas as pd
import pytest

from qfp import statements as st


def test_number_and_year_parsing():
    assert st._num("(1,234)") == -1234 and st._num("—") == 0 and st._num("1,234.5") == 1234.5
    assert np.isnan(st._num("Note 4a"))
    assert st._year("FY2024") == 2024 and st._year("FY24") == 2024 and st._year("December 31, 2023") == 2023
    assert st._year(pd.Timestamp("2025-01-31")) == 2025 and st._year("Notes") is None


def test_read_sheet_handles_title_units_merged_headers_and_newest_first():
    raw = pd.DataFrame([
        ["ACME plc", None, None, None],
        ["(In thousands of U.S. dollars)", None, None, None],
        [None, None, None, None],
        [None, "Note", "December 31, 2025", "December 31, 2024"],
        ["ASSETS", None, None, None],                       # merged section header: no numbers
        ["Trade receivables", "4", "(1,200)", "1,000"],
        ["Total assets", None, 5_000, 4_000],
    ])
    t, factor, unit = st.read_sheet(raw)
    assert factor == 1e3 and unit == "thousands"
    assert list(t.columns) == [2024, 2025]                  # oldest first after parsing
    assert t.loc["Trade receivables", 2025] == -1200 and "ASSETS" not in t.index


@pytest.mark.parametrize("label,expected", [
    ("Total current assets", "total_current_assets"), ("TOTAL ASSETS", "total_assets"),
    ("Total liabilities and shareholders' equity", "total_liabilities_and_equity"),
    ("Accounts receivable, net", "receivables"), ("Trade accounts receivable, less allowances", "receivables"),
    ("Net cash provided by (used for) operating activities", "op_cash_flow"),
    ("Cash, cash equivalents and restricted cash at end of year", "cash_end_of_period"),
    ("Cash and cash equivalents", "cash"), ("CONSOLIDATED NET INCOME", "net_income"),
    ("Purchases of stock for treasury", "share_repurchases"),
    ("Debtors", None), ("Stock", None),                      # left for the Claude fallback
])
def test_label_rules(label, expected):
    assert st.rule_map(label) == expected


def clean_table():
    years = [2022, 2023, 2024]
    d = {}
    for i, y in enumerate(years):
        rev = 100_000 * 1.05 ** i
        rec, inv, cash = rev * 0.15, rev * 0.1, 10_000 + 500 * i
        tca = rec + inv + cash + 2_000
        tnca = 60_000.0
        ta = tca + tnca
        eq = 50_000 + 1_000 * i
        d[y] = {"cash": cash, "receivables": rec, "inventories": inv, "total_current_assets": tca,
                "total_non_current_assets": tnca, "total_assets": ta, "total_current_liabilities": 20_000,
                "borrowings": 30_000, "total_liabilities": ta - eq, "total_equity": eq, "total_liabilities_and_equity": ta,
                "revenue": rev, "cogs": rev * 0.6, "net_income": rev * 0.1, "op_cash_flow": rev * 0.12}
    return pd.DataFrame(d)


CFG = {"balance_rel_tol": 0.0, "balance_tol_file_units": 1.5, "yoy_threshold": {"default": 0.75, "receivables": 0.25, "borrowings": 0.25},
       "divergence_pts": 0.1}


def test_clean_table_has_no_flags_and_each_error_type_is_caught():
    df = clean_table()
    assert st.run_checks(df, CFG) == [] and st.run_checks.n_tests > 50
    for kind, item, year in [("balance_break", "total_assets", 2023), ("receivables_inflate", None, 2024),
                             ("sign_flip", "inventories", 2022), ("drop_subtotal", "total_current_assets", None),
                             ("debt_spike", None, 2024)]:
        bad, e = st.inject(df, kind, year, item)
        flags = st.run_checks(bad, CFG)
        assert any(st.DETECTS[kind](e, f) for f in flags), kind


def test_balance_tolerance_in_file_units_catches_500_on_a_large_company():
    df = clean_table() * 1e3                                 # values in thousands of the file unit
    bad, _ = st.inject(df, "balance_break", 2023, unit=1.0)  # +500 is 0.0003% of assets
    assert not st.run_checks(bad, {**CFG, "balance_rel_tol": 0.005, "balance_tol_file_units": 0})
    assert any(f["type"] == "balance_mismatch" for f in st.run_checks(bad, CFG, unit=1.0))


def test_error_plan_is_fixed_by_seed_and_avoids_adjacent_years():
    df = clean_table()
    p1, p2 = st.plan_errors(df, 3), st.plan_errors(df, 3)
    assert p1 == p2 and len(p1) == 10
    assert sorted({e["kind"] for e in p1}) == sorted(st.ERROR_TYPES)
    rec = sorted(e["year"] for e in p1 if e["kind"] == "receivables_inflate")
    assert rec == [2022, 2024]
