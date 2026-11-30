"""Earnings-call NLP signal extraction: the seed of the earnings-call analyst agent.

Two layers:
1. Deterministic text features that code can compute exactly (hedge-word counts,
   15-word quote context, label-based tone shares). These are used to check the LLM.
2. The LLM layer: the analyst prompt, a call to Claude, and a validator that checks
   the returned JSON against the schema the prompt asks for.
"""
from __future__ import annotations

import json
import re
from collections import Counter

HEDGE_WORDS = [
    "challenging", "headwinds", "softness", "uncertainty", "cautious",
    "normalization", "elongated", "mixed", "choppy", "transitory",
]
# Regex per hedge word. Singular/plural forms count ("headwind", "uncertainties").
HEDGE_PATTERNS = {
    "challenging": r"\bchallenging\b",
    "headwinds": r"\bheadwinds?\b",
    "softness": r"\bsoftness\b",
    "uncertainty": r"\buncertaint(?:y|ies)\b",
    "cautious": r"\bcautious\b",
    "normalization": r"\bnormali[sz]ation\b",
    "elongated": r"\belongated\b",
    "mixed": r"\bmixed\b",
    "choppy": r"\bchoppy\b",
    "transitory": r"\btransitory\b",
}

ENUMS = {
    "guidance_direction": ["raised", "reaffirmed", "lowered", "withdrawn", "not_provided"],
    "capex_tone": ["accelerating", "maintained", "decelerating", "paused"],
    "forward_looking_specificity": ["quantitative_guidance", "qualitative_only", "refused_to_guide"],
}

ANALYST_PROMPT = """You are a buy-side equity analyst specializing in quantitative NLP signal extraction for a long/short fundamental fund. Analyze the earnings call transcript provided and return a structured JSON object with the following fields: overall_sentiment_score (float 0-10 where 10 is exuberant and 0 is dire), tone_breakdown (positive%, neutral%, cautious% summing to 100), hedge_word_count (count occurrences of: challenging, headwinds, softness, uncertainty, cautious, normalization, elongated, mixed, choppy, transitory), guidance_direction (one of: raised, reaffirmed, lowered, withdrawn, not_provided), capex_tone (one of: accelerating, maintained, decelerating, paused), q_and_a_defensiveness_score (float 0-10 measuring how often management deflects, redirects, or provides non-answers to analyst questions), top_three_cautious_phrases (array of exact quotes with surrounding context of 15 words each, plus the speaker and timestamp if available), forward_looking_specificity (one of: quantitative_guidance, qualitative_only, refused_to_guide), and biggest_narrative_shift_vs_prior_quarter (one sentence identifying the most material change in framing). Score conservatively: do not inflate sentiment for boilerplate optimism. Return only the JSON object with no preamble, postamble, or markdown fences."""

RESPONSE_WEIGHT = {"direct": 0.0, "partial": 0.5, "deflect": 1.0}
SAFE_HARBOR_ROLE = "Head of Investor Relations"


# ---------- transcript helpers ----------
def load_transcript(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def sentences(tr: dict, skip_safe_harbor: bool = False):
    """Yield (segment, tone_label, sentence) for every sentence in the call."""
    for seg in tr["segments"]:
        if skip_safe_harbor and (seg.get("boilerplate") or seg["role"] == SAFE_HARBOR_ROLE):
            continue
        for tone, text in seg["s"]:
            yield seg, tone, text


def to_text(tr: dict) -> str:
    """Flatten to the plain 'Speaker [time]: text' transcript an LLM would see."""
    lines = [f"{tr['company']} - {tr['call']} - {tr['date']}", ""]
    for seg in tr["segments"]:
        body = " ".join(t for _, t in seg["s"])
        lines.append(f"[{seg['t']}] {seg['speaker']} ({seg['role']}): {body}")
    return "\n".join(lines)


# ---------- anonymised transcripts (hindsight check) ----------
BLIND_NOTE = ("This earnings call transcript has been anonymised: the company, people, products, dates and "
              "years are replaced by placeholders such as [COMPANY], [EXECUTIVE 1], [PRODUCT] and [YEAR]. "
              "Do not try to identify the company or the date; judge only the language of the call.")
ANALYST_FIRMS = ["Morgan Stanley", "Goldman Sachs", "Bank of America", "BofA Securities", "BofA", "Merrill Lynch",
                 "Citigroup", "Citi", "Barclays", "UBS", "Bernstein", "Evercore ISI", "Evercore", "Wolfe Research",
                 "Wolfe", "Jefferies", "Wells Fargo", "Deutsche Bank", "Credit Suisse", "RBC Capital Markets", "RBC",
                 "Mizuho", "KeyBanc", "Cowen", "TD Securities", "TD Cowen", "Raymond James", "Piper Sandler", "BMO",
                 "Guggenheim", "Melius", "Truist", "Oppenheimer", "Baird", "Redburn", "HSBC", "Seaport",
                 "MoffettNathanson", "Vertical Research", "Rothschild", "Autonomous Research", "Scotiabank",
                 "Susquehanna", "Needham", "Stifel", "Bernstein Research", "Atlantic Equities", "Loop Capital",
                 "Wolfe Research", "Tigress", "Cleveland Research", "Telsey", "Exane", "Societe Generale", "Macquarie"]
COMMON_WORDS = {"chase", "always", "dawn", "native", "visible", "spirit", "mobile", "frontier"}
MONTHS = r"January|February|March|April|May|June|July|August|September|October|November|December|" \
         r"Jan\.|Feb\.|Mar\.|Apr\.|Jun\.|Jul\.|Aug\.|Sept?\.|Oct\.|Nov\.|Dec\."


def anonymise(text: str, speakers: dict[str, str], terms: dict[str, str]) -> str:
    """Replace people, firms, products, months, quarters and years with placeholders.

    ``speakers``: full name -> label (e.g. "[EXECUTIVE 1]"); first and last names are replaced too
    (case-sensitive, so the word "mark" survives but the name "Mark" does not).
    ``terms``: company names, short forms, tickers and give-away products -> placeholder
    (case-sensitive, whole words, longest first: brand names are capitalised, and a case-blind
    match would also hit ordinary words like "always" or "chase").
    """
    # Company names also in other cases ("NIKE's"), except ones that are ordinary words ("chase").
    rules = [(re.escape(k), v, re.I if v == "[COMPANY]" and k.lower() not in COMMON_WORDS else 0)
             for k, v in terms.items()]
    rules += [(re.escape(f), "[FIRM]", 0) for f in ANALYST_FIRMS]
    for name, lab in speakers.items():
        rules.append((re.escape(name), lab, 0))
        for part in re.split(r"[\s.]+", name):
            if len(part) > 2 and part[0].isupper():
                rules.append((re.escape(part), lab, 0))
    rules.sort(key=lambda r: -len(r[0]))
    for pat, rep, flags in rules:
        text = re.sub(rf"(?<!\w){pat}(?:'s)?(?!\w)", rep, text, flags=flags)
    text = re.sub(r"(?<![\w@])(?:[\w-]+\.)+(?:com|net|org)(?:/[^\s,;)]*)?", "[WEBSITE]", text, flags=re.I)
    text = re.sub(r"\b(?:19|20)\d{2}\b", "[YEAR]", text)
    text = re.sub(r"(?<![\w$])'\d{2}\b", "[YEAR]", text)                     # fiscal '25
    text = re.sub(rf"\b(?:{MONTHS})(?:\s+\d{{1,2}}(?:st|nd|rd|th)?)?", "[MONTH]", text)
    text = re.sub(r"\b(?:first|second|third|fourth|1st|2nd|3rd|4th)[- ]quarter\b", "[QUARTER] quarter", text, flags=re.I)
    text = re.sub(r"\b(?:Q[1-4]|F?Y?Q[1-4]|[1-4]Q|H[12])\b", "[QUARTER]", text)
    return text


def to_blind_text(tr: dict, terms: dict[str, str]) -> str:
    """``to_text`` with every speaker, the header and the body anonymised."""
    labels, n = {}, {"Management": 0, "Analyst": 0}
    for seg in tr["segments"]:
        sp, role = seg["speaker"], seg["role"]
        if sp not in labels and role in n:
            n[role] += 1
            labels[sp] = f"[{'EXECUTIVE' if role == 'Management' else 'ANALYST'} {n[role]}]"
    lines = ["[COMPANY] - [QUARTER] [YEAR] earnings call", ""]
    for seg in tr["segments"]:
        body = " ".join(t for _, t in seg["s"])
        who = labels.get(seg["speaker"], seg["speaker"])
        lines.append(f"[{seg['t']}] {who} ({seg['role']}): {body}")
    return BLIND_NOTE + "\n\n" + anonymise("\n".join(lines), labels, terms)


# ---------- real transcripts ----------
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")
SAFE_HARBOR_HINT = re.compile(r"forward[- ]looking statements", re.I)
HEADER_SPEAKERS = {"executives", "analysts", "unknown", "participants", "corporate participants", "conference call participants"}
NEGATION = r"\b(?:not|no|never|isn't|won't|wasn't|aren't|without)\b(?:\W+\w+){0,6}?\W+"
QA_START_HINT = re.compile(r"(question[- ]and[- ]answer|first question|open (?:up )?the (?:call|line) for questions)", re.I)


def from_structured(rec: dict) -> dict:
    """Convert one row of the Hugging Face `kurry/sp500_earnings_transcripts` dataset
    (`structured_content` = list of {speaker, text}) into this module's transcript format.

    Real transcripts have no tone or response labels, so every sentence gets "=" and
    the LLM supplies the judgement fields. Sections are guessed: everything after the
    operator first invites questions is Q&A. Paragraphs that read the safe-harbor
    statement are flagged as boilerplate so hedge counts can skip them.
    """
    segs, section, seen_speaker = [], "prepared", False
    for i, turn in enumerate(rec["structured_content"]):
        speaker, text = (turn.get("speaker") or "Unknown").strip(), (turn.get("text") or "").strip()
        if not text:
            continue
        is_op = speaker.lower().startswith("operator")
        is_header = speaker.lower() in HEADER_SPEAKERS  # transcript headers listing names, not speech
        # The operator's welcome often says "there will be a Q&A session later", so Q&A
        # only starts at an operator turn that comes after someone else has spoken.
        if section == "prepared" and is_op and seen_speaker and QA_START_HINT.search(text):
            section = "qa"
        seen_speaker = seen_speaker or not (is_op or is_header)
        segs.append({
            "t": f"turn {i}", "speaker": speaker, "role": "Operator" if is_op else "Header" if is_header else "",
            "section": section, "boilerplate": bool(SAFE_HARBOR_HINT.search(text)) and section == "prepared",
            "s": [["=", x] for x in SENT_SPLIT.split(text) if x],
        })
    # Speakers in the prepared remarks are management; anyone else in Q&A is an analyst.
    mgmt = {g["speaker"] for g in segs if g["section"] == "prepared" and not g["role"]}
    for g in segs:
        if not g["role"]:
            g["role"] = "Management" if g["speaker"] in mgmt else "Analyst"
    return {"company": rec.get("company_name", ""), "ticker": rec.get("symbol", ""),
            "call": f"Q{rec.get('quarter')} {rec.get('year')} earnings call", "date": str(rec.get("date", "")),
            "segments": segs}


def coverage(rec: dict) -> float:
    """Share of the raw `content` words that made it into `structured_content`.
    Low values mean the speaker split in the source is broken for this call."""
    total = len((rec.get("content") or "").split()) or 1
    return sum(len((t.get("text") or "").split()) for t in rec["structured_content"]) / total


def _count(pat: str, text: str, skip_negated: bool) -> int:
    n = len(re.findall(pat, text, flags=re.I))
    if skip_negated:  # "not going to be a headwind" is not a hedge
        n -= len(re.findall(NEGATION + pat.removeprefix(r"\b"), text, flags=re.I))
    return max(n, 0)


def hedge_hits(tr: dict, skip_safe_harbor: bool = True) -> list[dict]:
    """Every hedge-word hit with its speaker, role, whether it is negated, and its sentence."""
    rows = []
    for seg, _, text in sentences(tr, skip_safe_harbor):
        for w, pat in HEDGE_PATTERNS.items():
            n, kept = len(re.findall(pat, text, flags=re.I)), _count(pat, text, True)
            for k in range(n):
                rows.append({"word": w, "speaker": seg["speaker"], "role": seg["role"], "section": seg["section"],
                             "negated": k >= kept, "sentence": text})
    return rows


def verify_quotes(tr: dict, quotes: list[str]) -> list[bool]:
    """True where a quote appears word for word in the transcript (whitespace and case ignored)."""
    norm = lambda x: re.sub(r"\s+", " ", re.sub(r"[\"“”‘’'…]", "", x)).strip().lower()
    body = norm(" ".join(t for _, _, t in sentences(tr)))
    return [norm(q).strip(". ") in body for q in quotes]


# ---------- deterministic features ----------
def hedge_word_counts(tr: dict, skip_safe_harbor: bool = False, management_only: bool = False,
                      skip_negated: bool = False) -> dict:
    """Hedge-word counts. management_only drops analysts, the operator and header turns;
    skip_negated drops hits like "not going to be a headwind"."""
    counts = Counter({w: 0 for w in HEDGE_WORDS})
    for seg, _, text in sentences(tr, skip_safe_harbor):
        if management_only and (seg["role"].startswith("Analyst") or seg["role"] in ("Operator", "Header")):
            continue
        for w, pat in HEDGE_PATTERNS.items():
            counts[w] += _count(pat, text, skip_negated)
    return dict(counts)


def tone_breakdown(tr: dict, sections=None) -> dict:
    """Word-weighted share of positive / neutral / cautious management sentences.

    Analyst questions and the safe-harbor boilerplate are left out: we score how
    management talks, not how analysts ask.
    """
    words = Counter()
    for seg, tone, text in sentences(tr, skip_safe_harbor=True):
        if seg["role"].startswith("Analyst") or seg["role"] in ("Operator", "Header"):
            continue
        if sections and seg["section"] not in sections:
            continue
        words[tone] += len(text.split())
    total = sum(words.values()) or 1
    pct = {k: round(100 * words[s] / total) for k, s in
           [("positive", "+"), ("neutral", "="), ("cautious", "-")]}
    pct["neutral"] += 100 - sum(pct.values())  # make rounding sum to exactly 100
    return pct


def defensiveness_score(tr: dict) -> float:
    """0 = every analyst question answered directly, 10 = every one deflected."""
    labels = [seg["response"] for seg in tr["segments"] if seg.get("response")]
    return round(10 * sum(RESPONSE_WEIGHT[r] for r in labels) / len(labels), 1)


def quote_context(tr: dict, phrase: str, window: int = 15) -> dict | None:
    """Find `phrase` and return a `window`-word span centred on it, with speaker and time."""
    for seg in tr["segments"]:
        body = " ".join(t for _, t in seg["s"])
        idx = body.lower().find(phrase.lower())
        if idx < 0:
            continue
        before = body[:idx].split()
        hit = phrase.split()
        after = body[idx + len(phrase):].split()
        pad = max(window - len(hit), 0)
        left = before[-(pad // 2):] if pad // 2 else []
        right = after[: pad - len(left)]
        return {"quote": " ".join(left + [body[idx:idx + len(phrase)]] + right),
                "speaker": f"{seg['speaker']}, {seg['role']}", "timestamp": seg["t"]}
    return None


# ---------- judgement labels (from an LLM) ----------
LABEL_PROMPT = """You are labelling an earnings call for a long/short fund. You get the call as numbered turns,
each split into numbered sentences, plus the prior quarter's call. Return only JSON with:
- "tones": {turn_index: string with one character per sentence: "+" positive, "=" neutral/factual, "-" cautious}
  for every Management turn. Score conservatively: boilerplate optimism ("we are excited", "well positioned") is "=".
- "qa": list of {"q": n, "question_turn": i, "answer_turns": [i, ...], "topic": "<= 8 words",
  "grade": "direct" | "partial" | "deflect"} for every analyst question.
- "overall_sentiment_score": float 0-10 (10 exuberant, 0 dire), conservative.
- "guidance_direction": raised | reaffirmed | lowered | withdrawn | not_provided, with "guidance_evidence" (exact sentence).
- "capex_tone": accelerating | maintained | decelerating | paused, with "capex_evidence".
- "forward_looking_specificity": quantitative_guidance | qualitative_only | refused_to_guide, with "specificity_evidence".
- "cautious_phrases": 3 items {"phrase": exact substring of one turn, "turn": i, "why": one sentence}.
- "then_vs_now": 4 items {"topic", "then", "now"} comparing the prior call with this one.
- "biggest_narrative_shift_vs_prior_quarter": one sentence."""


def apply_labels(tr: dict, labels: dict) -> dict:
    """Copy LLM labels onto a transcript: sentence tones and Q&A answer grades."""
    for k, tones in labels["tones"].items():
        seg = tr["segments"][int(k)]
        if len(tones) != len(seg["s"]):
            raise ValueError(f"turn {k}: {len(tones)} tone labels for {len(seg['s'])} sentences")
        seg["s"] = [[t, x] for t, (_, x) in zip(tones, seg["s"])]
    for qa in labels["qa"]:
        tr["segments"][qa["question_turn"]]["q"] = qa["q"]
        for j, a in enumerate(qa["answer_turns"]):
            tr["segments"][a]["q"] = qa["q"]
            if j == 0:
                tr["segments"][a]["response"] = qa["grade"]
    return tr


def label_with_claude(tr: dict, prior: dict, model: str = "claude-sonnet-5-5") -> dict:
    """Ask Claude for the judgement labels (needs ANTHROPIC_API_KEY)."""
    import anthropic

    def numbered(t):
        return "\n".join(f"[turn {i} | {g['speaker']} | {g['role']} | {g['section']}] " +
                         " ".join(f"({j}) {x}" for j, (_, x) in enumerate(g["s"])) for i, g in enumerate(t["segments"]))
    msg = anthropic.Anthropic().messages.create(
        model=model, max_tokens=16000, system=LABEL_PROMPT,
        messages=[{"role": "user", "content": f"PRIOR CALL:\n{to_text(prior)}\n\nCALL TO LABEL:\n{numbered(tr)}"}])
    return json.loads(msg.content[0].text)


# ---------- LLM layer ----------
def call_llm(transcript_text: str, prior_quarter: str = "", model: str = "claude-sonnet-5-5") -> dict:
    """Send the analyst prompt + transcript to Claude and parse the JSON reply."""
    import anthropic  # optional dependency: pip install anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    user = transcript_text
    if prior_quarter:
        user = f"Prior quarter summary (for the narrative-shift field):\n{prior_quarter}\n\nTranscript:\n{transcript_text}"
    msg = client.messages.create(
        model=model, max_tokens=16000, system=ANALYST_PROMPT,
        messages=[{"role": "user", "content": user}],
    )
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Reply was cut off; raise max_tokens")
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)      # the prompt forbids fences; tolerate them
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


def validate_output(out: dict) -> list[str]:
    """Return a list of schema problems (empty list = valid)."""
    errs = []
    for f in ["overall_sentiment_score", "q_and_a_defensiveness_score"]:
        v = out.get(f)
        if not isinstance(v, (int, float)) or not 0 <= v <= 10:
            errs.append(f"{f} must be a number in [0, 10], got {v!r}")
    # The prompt writes "positive%" etc., so "positive_pct" keys are an equally valid reading.
    tb = {k.removesuffix("_pct").removesuffix("%"): v for k, v in (out.get("tone_breakdown") or {}).items()}
    if set(tb) != {"positive", "neutral", "cautious"} or round(sum(tb.values())) != 100:
        errs.append(f"tone_breakdown must have positive/neutral/cautious summing to 100, got {tb!r}")
    # "hedge_word_count" can be read as one total or as a count per word (plus total / notes).
    hw = out.get("hedge_word_count")
    per_word = isinstance(hw, dict) and all(isinstance(hw.get(w, 0), (int, float)) for w in HEDGE_WORDS) \
        and any(w in hw for w in HEDGE_WORDS)
    if not (isinstance(hw, (int, float)) and hw >= 0) and not per_word:
        errs.append("hedge_word_count must be a total or a count per hedge word")
    for f, allowed in ENUMS.items():
        if out.get(f) not in allowed:
            errs.append(f"{f} must be one of {allowed}, got {out.get(f)!r}")
    if len(out.get("top_three_cautious_phrases", [])) != 3:
        errs.append("top_three_cautious_phrases must have exactly 3 items")
    if not isinstance(out.get("biggest_narrative_shift_vs_prior_quarter"), str):
        errs.append("biggest_narrative_shift_vs_prior_quarter must be one sentence")
    return errs
