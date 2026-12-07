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


def _client():
    import anthropic  # optional dependency
    return anthropic.Anthropic()   # reads ANTHROPIC_API_KEY


def to_text(payload) -> str:
    return payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=str)


def parse_json(text: str):
    """Strip ``` fences and any words around the JSON object or list."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError("no JSON in reply")
    i = min(starts)
    j = text.rfind("}" if text[i] == "{" else "]")
    return json.loads(text[i: j + 1])


def ask(system: str, payload, max_tokens: int = 16000, as_json: bool = False, effort: str = "high"):
    """One Claude call. Raises instead of silently returning a cut-off or declined answer."""
    msg = _client().beta.messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": to_text(payload)}],
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined: {getattr(msg, 'stop_details', '')}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Reply was cut off; raise max_tokens")
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    return parse_json(text) if as_json else text


# ------------------------------------------------------------------ checks
_NUM = re.compile(r"(?<![\w.])[-−]?\$?\d[\d,]*(?:\.\d+)?\s*(?:%|bn|billion|m|million|x)?", re.I)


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
        if not any(abs(x - k) <= rel_tol * max(abs(k), 1e-9) or abs(x - k) < 0.051 for k in known):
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
