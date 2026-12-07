"""Tests for the shared Claude helper and the FRED loader (no network)."""
from types import SimpleNamespace

import pytest

from qfp import data, llm


def fake_reply(blocks, stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type=t, text=x) for t, x in blocks])


class FakeClient:
    def __init__(self, reply):
        self.reply, self.messages = reply, self

    def create(self, **kw):
        self.kw = kw
        return self.reply


def test_ask_skips_thinking_blocks_and_parses_fenced_json(monkeypatch):
    fc = FakeClient(fake_reply([("thinking", "hmm"), ("text", 'Here:\n```json\n{"a": 1, "b": [2]}\n```')]))
    monkeypatch.setattr(llm, "_client", fc)
    assert llm.ask("sys", {"x": 1}, as_json=True) == {"a": 1, "b": [2]}
    assert fc.kw["system"] == "sys" and '"x": 1' in fc.kw["messages"][0]["content"]


def test_ask_raises_when_the_reply_is_cut_off(monkeypatch):
    monkeypatch.setattr(llm, "_client", FakeClient(fake_reply([("text", '{"a":')], stop="max_tokens")))
    with pytest.raises(RuntimeError, match="max_tokens"):
        llm.ask("sys", "hi")


def test_parse_fred_csv_drops_missing_days():
    s = data.parse_fred_csv("observation_date,DGS10\n2026-12-01,5.06\n2026-12-02,.\n2026-12-03,5.08\n", "DGS10")
    assert list(s) == [5.06, 5.08] and str(s.index[-1].date()) == "2026-12-03"
