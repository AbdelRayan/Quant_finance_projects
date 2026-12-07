from types import SimpleNamespace

import pandas as pd
import pytest

from qfp import llm, rates


def test_parse_json_strips_fences_and_words():
    assert llm.parse_json('Here:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json("[1, 2]") == [1, 2]


def test_numbers_in_units():
    assert llm.numbers_in("Revenue $3.2bn, margin 41.5%, debt 250 million") == [3.2e9, 41.5, 250e6]


def test_check_numbers_flags_only_unsupported():
    data = {"revenue": 3.2e9, "gross_margin": 0.415, "years": [2023, 2024]}
    text = "In 2024 revenue was $3.2bn and gross margin 41.5%, while EBIT rose 17.3%."
    assert llm.check_numbers(text, data) == [17.3]


def test_check_quotes():
    src = "We expect demand to remain soft through the second half of the year."
    r = llm.check_quotes(["demand to remain soft", "demand will boom"], src)
    assert r[0]["found"] and not r[1]["found"]


def test_ask_raises_on_cutoff(monkeypatch):
    fake = SimpleNamespace(stop_reason="max_tokens", content=[])
    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=lambda **k: fake)))
    monkeypatch.setattr(llm, "_client", lambda: client)
    with pytest.raises(RuntimeError):
        llm.ask("sys", {"x": 1})


def test_ask_returns_json(monkeypatch):
    fake = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text='{"ok": true}')])
    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=lambda **k: fake)))
    monkeypatch.setattr(llm, "_client", lambda: client)
    assert llm.ask("sys", "hi", as_json=True) == {"ok": True}


def test_risk_free_rate_fallback(monkeypatch):
    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(rates, "fred_series", boom)
    r, src = rates.risk_free_rate()
    assert 0 < r < 0.1 and "fallback" in src


def test_risk_free_rate_latest(monkeypatch):
    s = pd.Series([4.10, 4.21], index=pd.to_datetime(["2026-12-03", "2026-12-04"]))
    monkeypatch.setattr(rates, "fred_series", lambda *a, **k: s)
    r, src = rates.risk_free_rate()
    assert r == pytest.approx(0.0421) and src.startswith("2026-12-04")
