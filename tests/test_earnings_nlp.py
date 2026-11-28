from pathlib import Path

from qfp import earnings_nlp as nlp

TR = nlp.load_transcript(Path(__file__).parents[1] / "projects/06_earnings_call_agent/sample_transcript.json")


def test_hedge_counts():
    c = nlp.hedge_word_counts(TR)
    assert sum(c.values()) == 14
    assert c["uncertainty"] == 2  # one is the safe-harbor "uncertainties"
    assert sum(nlp.hedge_word_counts(TR, skip_safe_harbor=True).values()) == 13


def test_tone_sums_to_100():
    assert sum(nlp.tone_breakdown(TR).values()) == 100


def test_defensiveness():
    assert nlp.defensiveness_score(TR) == 5.0


def test_quote_context_is_15_words_and_exact():
    q = nlp.quote_context(TR, "elongated sales cycles")
    assert len(q["quote"].split()) == 15
    assert q["timestamp"] == "00:01:40"


def test_validator_flags_bad_enum():
    errs = nlp.validate_output({"guidance_direction": "up"})
    assert any("guidance_direction" in e for e in errs)
