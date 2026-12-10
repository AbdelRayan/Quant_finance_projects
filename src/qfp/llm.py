"""Shared Claude helper for Projects 9-11 (memo, statement analyser, portfolio risk).

Design rule from Projects 6-8: code does the maths, Claude reads and writes text, and code then
checks what Claude wrote. ``ask`` makes the call; ``check_numbers`` and ``check_quotes`` verify the
answer against the data it was given.

Needs ``pip install -e ".[memo]"`` and ANTHROPIC_API_KEY in the environment.
"""
from __future__ import annotations

import json
import re
import unicodedata
from difflib import SequenceMatcher

MODEL = "claude-opus-5-5"   # same model as Projects 6-8
_client = None


def client():
    global _client
    if _client is None:
        import anthropic  # optional dependency
        _client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY
    return _client


def to_text(payload) -> str:
    return payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=str)


def parse_json(text: str):
    """The JSON object or list inside ``text`` (code fences and surrounding words ignored)."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError(f"no JSON in reply: {text[:200]!r}")
    i = min(starts)
    j = text.rfind("}" if text[i] == "{" else "]")
    return json.loads(text[i: j + 1])


def ask(system: str, payload, max_tokens: int = 16_000, as_json: bool = False, model: str = MODEL):
    """One call: ``system`` prompt + ``payload`` (str, or anything JSON-serialisable).

    Joins only the *text* blocks (the model may think first), and raises instead of returning a
    reply that was cut off at ``max_tokens`` or declined.
    """
    resp = client().messages.create(model=model, max_tokens=max_tokens, system=system,
                                    messages=[{"role": "user", "content": to_text(payload)}])
    if resp.stop_reason == "max_tokens":
        raise RuntimeError(f"reply cut off at max_tokens={max_tokens}; raise it")
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined to answer")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    return parse_json(text) if as_json else text


# ------------------------------------------------------------------ checks
# unit words must end there: "9 months" is not 9 million
_NUM = re.compile(r"(?<![\w.])[-−]?\$?\d[\d,]*(?:\.\d+)?\s*(?:%|bn\b|billion\b|million\b|m\b|x\b)?", re.I)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def numbers_in(text: str) -> list[float]:
    out = []
    for m in _NUM.finditer(text):
        raw = m.group(0).lower().replace("−", "-").replace("$", "").replace(",", "").strip()
        mult = 1.0
        for suf, f in (("billion", 1e9), ("bn", 1e9), ("million", 1e6), ("m", 1e6), ("%", 1.0), ("x", 1.0)):
            if raw.endswith(suf):
                raw, mult = raw[: -len(suf)].strip(), f
                break
        try:
            out.append(float(raw) * mult)
        except ValueError:
            pass
    return out


def _flatten(data) -> list[float]:
    if isinstance(data, dict):
        return [v for x in data.values() for v in _flatten(x)]
    if isinstance(data, (list, tuple)):
        return [v for x in data for v in _flatten(x)]
    if isinstance(data, bool):
        return []
    if isinstance(data, (int, float)):
        return [float(data)]
    if isinstance(data, str):
        return numbers_in(data)
    return []


def check_numbers(text: str, data, rel_tol: float = 0.01, ignore=(0, 1, 2, 3, 4, 5, 10, 100)) -> list[float]:
    """Numbers in ``text`` that match no number in ``data`` (also tried x100 and /100 for percent
    vs fraction, and /1e6, /1e9 for units). Years and small counts in ``ignore`` are skipped."""
    known = []
    for v in _flatten(data):
        known += [v, v * 100, v / 100, v / 1e6, v / 1e9, v * 1e6, v * 1e9]
    bad = []
    for x in numbers_in(text):
        if x in ignore or (1900 <= x <= 2100 and float(x).is_integer()):
            continue
        # signs are compared loosely: "fell 78.1%" is the same fact as a change of -78.1
        if not any(abs(abs(x) - abs(k)) <= rel_tol * max(abs(k), 1e-9) or abs(abs(x) - abs(k)) < 0.051 for k in known):
            bad.append(x)
    return bad


def check_quotes(quotes: list[str], source: str, min_ratio: float = 0.92) -> list[dict]:
    """Is each quote word for word (or almost) in the source text?"""
    src = _norm(source)
    out = []
    for q in quotes:
        nq = _norm(q).strip('"')
        if nq and nq in src:
            out.append({"quote": q, "found": True, "ratio": 1.0})
            continue
        best = 0.0
        n = len(nq)
        step = max(1, n // 4)
        for i in range(0, max(1, len(src) - n + 1), step):
            best = max(best, SequenceMatcher(None, nq, src[i: i + n]).ratio())
        out.append({"quote": q, "found": best >= min_ratio, "ratio": round(best, 3)})
    return out
