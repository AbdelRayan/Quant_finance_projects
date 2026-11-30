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


def test_apply_labels_and_viz():
    import matplotlib
    matplotlib.use("Agg")
    from qfp import earnings_viz as viz
    rec = {"structured_content": [
        {"speaker": "Operator", "text": "Welcome."},
        {"speaker": "CEO", "text": "Sales fell. Margins were challenging. We launched a great product."},
        {"speaker": "Operator", "text": "Our first question comes from Bob."},
        {"speaker": "Bob", "text": "What is next year's guide?"},
        {"speaker": "CEO", "text": "Too early to say. We are confident in the long term."}]}
    tr = nlp.from_structured(rec)
    labels = {"tones": {"1": "--+", "4": "=="}, "qa": [{"q": 1, "question_turn": 3, "answer_turns": [4],
              "topic": "Next year", "grade": "deflect"}],
              "overall_sentiment_score": 3.0, "guidance_direction": "not_provided", "guidance_evidence": "$1",
              "capex_tone": "maintained", "capex_evidence": "", "forward_looking_specificity": "refused_to_guide",
              "specificity_evidence": "", "cautious_phrases": [{"phrase": "Sales fell", "turn": 1, "why": "x"}],
              "then_vs_now": [{"topic": "a", "then": "b", "now": "c"}], "biggest_narrative_shift_vs_prior_quarter": "s"}
    nlp.apply_labels(tr, labels)
    assert nlp.defensiveness_score(tr) == 10.0
    assert nlp.tone_breakdown(tr)["cautious"] > 0
    for f in [viz.sentiment_gauge(3.0, "t", 5.0), viz.tone_bars({"All": nlp.tone_breakdown(tr)}, "t"),
              viz.tone_ribbon(tr, "t"), viz.hedge_bars(nlp.hedge_word_counts(tr), "t"), viz.enum_badges(labels, "t"),
              viz.qa_chart(tr, labels, "t"), viz.quote_cards(tr, labels, "t"), viz.then_vs_now(labels, "t", "a", "b")]:
        f.canvas.draw()


def test_validator_accepts_both_readings_of_tone_and_hedge_fields():
    base = {"overall_sentiment_score": 6.0, "q_and_a_defensiveness_score": 4.0, "guidance_direction": "raised",
            "capex_tone": "maintained", "forward_looking_specificity": "qualitative_only",
            "top_three_cautious_phrases": [{}, {}, {}], "biggest_narrative_shift_vs_prior_quarter": "x"}
    ok1 = {**base, "tone_breakdown": {"positive_pct": 50, "neutral_pct": 30, "cautious_pct": 20}, "hedge_word_count": 7}
    ok2 = {**base, "tone_breakdown": {"positive": 50, "neutral": 30, "cautious": 20},
           "hedge_word_count": {"headwinds": 3, "mixed": 1, "total": 4, "note": "plural counted"}}
    bad = {**base, "tone_breakdown": {"positive": 50, "neutral": 30, "cautious": 10}, "hedge_word_count": "many"}
    assert nlp.validate_output(ok1) == [] and nlp.validate_output(ok2) == []
    assert len(nlp.validate_output(bad)) == 2


def test_anonymise_removes_names_firms_dates_and_keeps_ordinary_words():
    text = ("Thanks, Tim. It's Erik from Morgan Stanley. NIKE's iPhone sales in the September quarter of "
            "fiscal '24 and Q3 2024 rose; see investors.nike.com. We always chase growth. Mark said mark.")
    out = nlp.anonymise(text, {"Tim Cook": "[EXECUTIVE 1]", "Erik Woodring": "[ANALYST 1]", "Mark Lee": "[ANALYST 2]"},
                        {"Nike": "[COMPANY]", "Chase": "[COMPANY]", "iPhone": "[PRODUCT]"})
    for gone in ["Tim", "Erik", "Morgan", "NIKE", "iPhone", "September", "2024", "'24", "Q3", "nike.com", "Mark said"]:
        assert gone not in out, gone
    assert "[EXECUTIVE 1]" in out and "[FIRM]" in out and "[YEAR]" in out and "investors.[COMPANY].com" in out
    assert "always chase growth" in out and "said mark" in out     # ordinary words survive
