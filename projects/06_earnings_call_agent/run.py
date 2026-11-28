"""Project 6 seed: earnings-call analyst agent.

    python projects/06_earnings_call_agent/run.py          # deterministic features + reference JSON
    python projects/06_earnings_call_agent/run.py --llm    # also ask Claude (needs ANTHROPIC_API_KEY)

Writes reference_output.json: the answer the prompt should produce for the sample call.
Count-type fields come from code; judgement fields are hand-scored by the rules in README.md.
"""
import json
import sys
from pathlib import Path

from qfp import earnings_nlp as nlp

HERE = Path(__file__).parent
tr = nlp.load_transcript(HERE / "sample_transcript.json")

hedges = nlp.hedge_word_counts(tr)
hedges_ex = nlp.hedge_word_counts(tr, skip_safe_harbor=True)
phrases = [nlp.quote_context(tr, p) for p in [
    "we now expect to land toward the lower end",
    "phase the second stage of our Monterrey expansion",
    "elongated sales cycles",
]]

reference = {
    "overall_sentiment_score": 3.8,
    "tone_breakdown": nlp.tone_breakdown(tr),
    "hedge_word_count": {**hedges, "total": sum(hedges.values())},
    "guidance_direction": "reaffirmed",
    "capex_tone": "decelerating",
    "q_and_a_defensiveness_score": nlp.defensiveness_score(tr),
    "top_three_cautious_phrases": phrases,
    "forward_looking_specificity": "quantitative_guidance",
    "biggest_narrative_shift_vs_prior_quarter": (
        "Management moved from calling the industrial recovery 'firmly underway' to describing "
        "demand as mixed, choppy and elongated, and pushed Monterrey phase two out a year, "
        "so data-center cooling is now the only growth story they defend."
    ),
}
assert not nlp.validate_output(reference), nlp.validate_output(reference)

extras = {
    "hedge_total_excluding_safe_harbor": sum(hedges_ex.values()),
    "tone_prepared_remarks": nlp.tone_breakdown(tr, {"prepared", "closing"}),
    "tone_q_and_a": nlp.tone_breakdown(tr, {"qa"}),
}
(HERE / "reference_output.json").write_text(json.dumps(reference, indent=2) + "\n")
print(json.dumps(reference, indent=2))
print(json.dumps(extras, indent=2))

if "--llm" in sys.argv:
    out = nlp.call_llm(nlp.to_text(tr), tr["prior_quarter_summary"])
    print("LLM output:", json.dumps(out, indent=2))
    print("Schema problems:", nlp.validate_output(out) or "none")
    print("Hedge count, code vs LLM:", reference["hedge_word_count"]["total"],
          out.get("hedge_word_count", {}).get("total"))
