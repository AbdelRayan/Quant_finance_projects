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


def test_from_structured_real_format():
    rec = {"symbol": "XYZ", "company_name": "XYZ Corp", "year": 2024, "quarter": 2, "date": "2024-08-01 17:00:00",
           "structured_content": [
               {"speaker": "Operator", "text": "Welcome. There will be a question-and-answer session later."},
               {"speaker": "Jane Doe", "text": "Today we will make forward-looking statements. Uncertainty applies."},
               {"speaker": "CEO", "text": "Demand was choppy. We see headwinds in PCs."},
               {"speaker": "Operator", "text": "We will now open the line for questions. First question comes from Bob."},
               {"speaker": "Bob", "text": "Why the softness?"},
           ]}
    tr = nlp.from_structured(rec)
    assert [s["section"] for s in tr["segments"]] == ["prepared"] * 3 + ["qa"] * 2
    assert tr["segments"][1]["boilerplate"]
    c = nlp.hedge_word_counts(tr, skip_safe_harbor=True)
    assert c["uncertainty"] == 0 and c["choppy"] == 1 and c["headwinds"] == 1 and c["softness"] == 1
    assert [g["role"] for g in tr["segments"]] == ["Operator", "Management", "Management", "Operator", "Analyst"]
    assert nlp.hedge_word_counts(tr, True, management_only=True)["softness"] == 0
    assert nlp.verify_quotes(tr, ["We see headwinds in PCs.", "made-up quote"]) == [True, False]


def test_negation_and_header_turns():
    rec = {"content": "x " * 10, "structured_content": [
        {"speaker": "Executives", "text": "Jane Doe - CEO"},
        {"speaker": "Analysts", "text": "Bob Roe - Bank"},
        {"speaker": "Operator", "text": "Welcome. Your first question will come later."},
        {"speaker": "Jane Doe", "text": "It is not going to be a headwind. FX was a headwind."},
        {"speaker": "Operator", "text": "Our first question comes from Bob."},
        {"speaker": "Bob Roe", "text": "Any headwinds?"}]}
    tr = nlp.from_structured(rec)
    assert [g["role"] for g in tr["segments"]] == ["Header", "Header", "Operator", "Management", "Operator", "Analyst"]
    assert nlp.hedge_word_counts(tr, management_only=True)["headwinds"] == 2
    assert nlp.hedge_word_counts(tr, management_only=True, skip_negated=True)["headwinds"] == 1
    hits = nlp.hedge_hits(tr)
    assert sum(h["negated"] for h in hits) == 1
    assert 0 < nlp.coverage(rec) < 10
