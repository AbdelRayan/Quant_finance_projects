"""The AI half of the fraud detector: read management's words, compare them with the numbers.

The numbers come from ``qfp.forensic`` (code). The LLM only does what code cannot: read the
MD&A / earnings-call text and spot where the story contradicts the numbers. Then code checks the
LLM's answer:

* every quote must be found word for word in the source text it names (``check_quote``),
* every number in ``metric_trend`` must match the ratio panel (``unsupported_numbers``),
* the pattern must be one of the 10 allowed labels and scores must be in 1..10.

Gaps that fail a check are kept but marked, so you can see what the model got wrong.
Needs ``pip install -e ".[forensic]"`` and an API key (ANTHROPIC_API_KEY).
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata

import pandas as pd

from . import forensic as fx

MODEL = "claude-opus-5-5"

# The prompt exactly as Abdel received it.
FULL_PROMPT = """You are a forensic accounting analyst in the style of a short-seller research firm. Given (1) the company's 5-year quantitative ratio panel with Beneish M-Score components, Altman Z-Score, accruals ratio, DSO, DIO, DPO, gross margin trend, SG&A as % revenue, cash conversion ratio, and any restatement history, and (2) the management commentary extracted from the MD&A section and earnings call transcripts for the same period, identify narrative-versus-numbers gaps. For each gap detected, output a JSON object with: gap_id, metric_trend (the specific quantitative observation including direction and magnitude), contradictory_management_claim (direct quote of fewer than 15 words with surrounding context, plus source and date), severity_score (float 1-10 where 10 is "this is almost certainly fraud"), fraud_pattern_match (one of: channel_stuffing, premature_revenue_recognition, capitalized_expenses, related_party_transactions, inventory_obsolescence_hiding, receivables_quality_deterioration, off_balance_sheet_concealment, cookie_jar_reserves, round_tripping, or none_yet), and recommended_diligence_step (what an analyst would do to confirm or refute the flag). Be skeptical but precise: only flag actual inconsistencies, not legitimate business explanations. End with a composite_risk_score (1-10) and a one-paragraph "short thesis or pass" recommendation written as if it will be read by a portfolio manager who has 30 seconds to decide."""

# Added so the answer can be checked by code. It does not change what is asked.
OUTPUT_CONTRACT = """
Output contract (so your answer can be machine-checked):
- Return only one JSON object: {"gaps": [...], "composite_risk_score": float, "recommendation": "short" | "pass" | "watch", "short_thesis_or_pass": "one paragraph"}.
- In each gap, contradictory_management_claim is an object: {"quote": "<exact words copied from the source, fewer than 15 words>", "context": "<one sentence describing what surrounds it>", "source_id": "<id of the source document>", "date": "<YYYY-MM-DD or fiscal year>"}.
- Copy quotes character for character from the source text. Do not paraphrase inside "quote".
- In metric_trend, use only numbers from the ratio panel (values or changes between its years). Name the years, e.g. "DSO rose from 61 days (2015) to 98 days (2018), +61%".
- Ratios in the panel are fractions (0.25 = 25%). DSO/DIO/DPO are in days. m_score above the beneish_threshold means "likely manipulator" in Beneish's model.
- If you find no real gap, return an empty gaps list and say "pass"."""


def system_prompt() -> str:
    return FULL_PROMPT + "\n" + OUTPUT_CONTRACT


# ------------------------------------------------------------------ text input
KEYWORDS = r"receivabl|collection|cash|working capital|days sales|DSO|inventor|margin|revenue|growth|customer|" \
           r"partner|escrow|trustee|third.party|acqui|goodwill|intangible|capitaliz|reserve|provision|" \
           r"restat|audit|related part|demand|channel|distribut|backlog|record|strong|robust|healthy"


def select_passages(text: str, max_chars: int = 40_000) -> str:
    """Keep the paragraphs most likely to talk about the numbers, up to ``max_chars``, in order."""
    if len(text) <= max_chars:
        return text
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    scored = sorted(range(len(paras)), key=lambda i: -len(re.findall(KEYWORDS, paras[i], re.I)) / (1 + len(paras[i]) / 2000))
    keep, total = set(), 0
    for i in scored:
        if total + len(paras[i]) > max_chars:
            continue
        keep.add(i)
        total += len(paras[i])
    return "\n\n".join(paras[i] for i in sorted(keep))


def build_user_message(company: str, panel_json: dict, sources: list[dict], max_chars: int = 40_000) -> str:
    """``sources``: list of {id, kind ("MD&A" / "earnings call" / "annual report"), date, text}."""
    docs = []
    for s in sources:
        body = select_passages(s["text"], max_chars)
        docs.append(f'<source id="{s["id"]}" kind="{s.get("kind", "MD&A")}" date="{s.get("date", "")}">\n{body}\n</source>')
    return (f"Company: {company}\n\n(1) Quantitative ratio panel (computed by code):\n"
            f"{json.dumps(panel_json, indent=1)}\n\n(2) Management commentary:\n" + "\n\n".join(docs))


def _client():
    import anthropic  # optional dependency
    return anthropic.Anthropic()


def analyse(company: str, panel_json: dict, sources: list[dict], effort: str = "high") -> dict:
    """One Claude call with the original prompt; returns the parsed JSON answer."""
    msg = _client().beta.messages.create(
        model=MODEL, max_tokens=32000, system=system_prompt(),
        messages=[{"role": "user", "content": build_user_message(company, panel_json, sources)}],
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",   # re-run elsewhere if declined
    )
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Reply was cut off; raise max_tokens")
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


# ------------------------------------------------------------------ checks
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace("­", "")
    s = re.sub(r"-\s*\n\s*", "", s)              # words split across PDF lines
    return re.sub(r"\s+", " ", s).strip().lower().strip(" .,;:\"'")


def check_quote(quote: str, text: str) -> dict:
    """Is ``quote`` really in ``text``? Returns status exact / near (>= 0.92 similar) / not_found."""
    q, t = _norm(quote), _norm(text)
    words = len(q.split())
    if not q:
        return {"status": "not_found", "similarity": 0.0, "words": 0, "match": ""}
    if q in t:
        return {"status": "exact", "similarity": 1.0, "words": words, "match": quote}
    # best window of the same length (cheap scan anchored on the rarest word of the quote)
    best, match = 0.0, ""
    anchor = max(q.split(), key=len)
    for m in re.finditer(re.escape(anchor[:6]), t):
        lo = max(0, m.start() - len(q))
        window = t[lo: m.start() + 2 * len(q)]
        sm = difflib.SequenceMatcher(None, q, window)
        blk = sm.find_longest_match(0, len(q), 0, len(window))
        start = max(0, blk.b - blk.a)
        cand = window[start: start + len(q)]
        ratio = difflib.SequenceMatcher(None, q, cand).ratio()
        if ratio > best:
            best, match = ratio, cand
    return {"status": "near" if best >= 0.92 else "not_found", "similarity": round(best, 3), "words": words, "match": match}


ALIASES = {  # words that name a panel metric in free text
    "dso": ["dso", "days sales", "receivable days", "days to pay", "collection period"],
    "dio": ["dio", "inventory days", "days inventory", "days of inventory"],
    "dpo": ["dpo", "payable days", "days payable"],
    "cash_conversion_cycle": ["cash conversion cycle", "ccc"],
    "cash_conversion": ["cash conversion", "of net income", "operating cash flow", "cash flow"],
    "accruals_ratio": ["accrual"],
    "gross_margin": ["gross margin", "margin"],
    "sga_pct_revenue": ["sg&a", "overhead", "selling, general"],
    "revenue": ["revenue", "sales"],
    "revenue_growth": ["revenue", "sales", "growth", "grew"],
    "receivables_growth": ["receivable"],
    "m_score": ["m-score", "m score", "beneish"],
    "altman_z": ["altman", "z-score", "z score"],
    **{k: [k.lower()] for k in ("DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI", "TATA")},
}


def _panel_numbers(panel_json: dict, metrics: set[str] | None = None) -> set[float]:
    """Numbers the model may legitimately quote for ``metrics`` (default: all): values, x100,
    years, and changes between years (relative %, multiple, difference).

    ``panel_json["variants"]`` (optional) maps a name to another {"years": ...} panel of the same
    company on a different definition (e.g. Wirecard like-for-like); its numbers count as well.
    """
    nums: set[float] = set()
    for v in (panel_json.get("variants") or {}).values():
        nums |= _panel_numbers(v, metrics)
    years = panel_json["years"]
    nums |= {float(y) for y in years}
    allm = {k for row in years.values() for k, v in row.items() if isinstance(v, (int, float))}
    for k in (allm & metrics) if metrics else allm:
        series = [(y, row.get(k)) for y, row in years.items() if isinstance(row.get(k), (int, float))]
        for _, v in series:
            nums |= {abs(v), abs(v) * 100}
        for i, (_, a) in enumerate(series):
            for _, b in series[i + 1:]:
                if a:
                    nums.add(abs(b / a - 1) * 100)          # relative change, %
                    nums.add(abs(b / a))                    # "2.3x"
                nums |= {abs(b - a), abs(b - a) * 100}      # change in days / percentage points
    return nums


def unsupported_numbers(text: str, panel_json: dict, rel_tol: float = 0.03, abs_tol: float = 0.6) -> list[str]:
    """Numbers in ``text`` that match nothing in the panel (within rounding).

    Each clause (split on ';' and sentence ends) is checked against the metrics it names, so
    "DSO 137 days" must match a DSO value or DSO change, not any number in the panel.
    """
    bad = []
    for clause in re.split(r";|\.\s|\n", text):
        low = clause.lower()
        named = {k for k, words in ALIASES.items() if any(w in low for w in words)}
        cands = _panel_numbers(panel_json, named or None)
        for m in re.finditer(r"(?<![\w.])-?(\d[\d,]*\.?\d*)", clause):
            v = float(m.group(1).replace(",", "").rstrip("."))
            if v in (0, 1, 2, 3, 4, 5, 10) and "." not in m.group(1):   # small counts ("3 years", "1-10")
                continue
            if not any(abs(v - c) <= max(abs_tol if v > 2 else 0.006, rel_tol * abs(c)) for c in cands):
                bad.append(m.group(0))
    return bad


def verify(answer: dict, panel_json: dict, sources: list[dict]) -> dict:
    """Run every check on the LLM answer; adds ``checks`` to each gap and a summary."""
    by_id = {s["id"]: s for s in sources}
    out = json.loads(json.dumps(answer))
    n_ok = 0
    for g in out.get("gaps", []):
        claim = g.get("contradictory_management_claim") or {}
        if isinstance(claim, str):
            claim = {"quote": claim}
        src = by_id.get(claim.get("source_id"))
        if src is None:   # model named no (or a wrong) source: search them all
            hits = [(s, check_quote(claim.get("quote", ""), s["text"])) for s in sources]
            src, q = max(hits, key=lambda h: h[1]["similarity"]) if hits else (None, check_quote("", ""))
        else:
            q = check_quote(claim.get("quote", ""), src["text"])
        problems = []
        if q["status"] == "not_found":
            problems.append("quote not found in the source text")
        if q["words"] >= 15:
            problems.append(f"quote has {q['words']} words (limit: fewer than 15)")
        if src is not None and claim.get("source_id") not in by_id:
            problems.append(f"source_id {claim.get('source_id')!r} unknown; quote found in {src['id']}")
        bad_nums = unsupported_numbers(str(g.get("metric_trend", "")), panel_json)
        if bad_nums:
            problems.append(f"numbers not in the panel: {', '.join(bad_nums)}")
        if g.get("fraud_pattern_match") not in fx.PATTERNS:
            problems.append(f"unknown pattern {g.get('fraud_pattern_match')!r}")
        sev = g.get("severity_score")
        if not isinstance(sev, (int, float)) or not 1 <= sev <= 10:
            problems.append(f"severity {sev!r} outside 1..10")
        g["checks"] = {"quote": q, "source_found": src["id"] if src else None,
                       "problems": problems, "passed": not problems}
        n_ok += not problems
    crs = out.get("composite_risk_score")
    out["verification"] = {"gaps": len(out.get("gaps", [])), "passed": n_ok,
                           "composite_in_range": isinstance(crs, (int, float)) and 1 <= crs <= 10}
    return out


def gaps_table(answer: dict) -> pd.DataFrame:
    rows = []
    for g in answer.get("gaps", []):
        c = g.get("contradictory_management_claim") or {}
        rows.append({"gap_id": g.get("gap_id"), "pattern": g.get("fraud_pattern_match"),
                     "severity": g.get("severity_score"), "metric_trend": g.get("metric_trend"),
                     "quote": c.get("quote") if isinstance(c, dict) else c,
                     "source": c.get("source_id") if isinstance(c, dict) else None,
                     "passed": g.get("checks", {}).get("passed"),
                     "problems": "; ".join(g.get("checks", {}).get("problems", []))})
    return pd.DataFrame(rows)
