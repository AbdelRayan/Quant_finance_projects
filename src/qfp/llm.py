"""Reusable Claude helper for the finance projects (09-11).

Same interface as the course's ``llm.py`` (``ask(system, payload, max_tokens, as_json)``), with
three fixes we needed in Projects 6 and 8:

* the model may think before it answers, so the reply is the join of all *text* blocks,
  not ``content[0]`` (which can be a thinking block);
* a reply cut off at ``max_tokens`` raises instead of returning half a JSON object
  (default budget 16,000 because thinking counts toward it);
* JSON is taken from the first ``{``/``[`` to the last ``}``/``]``, so code fences or a stray
  sentence around it do not break parsing.

Needs ``pip install anthropic`` and ANTHROPIC_API_KEY.
"""
from __future__ import annotations

import json
import re

MODEL = "claude-sonnet-5-5"
_client = None


def client():
    global _client
    if _client is None:
        import anthropic  # optional dependency
        _client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY
    return _client


def parse_json(text: str):
    """The JSON object or array inside ``text`` (fences and surrounding words ignored)."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError(f"no JSON in reply: {text[:200]!r}")
    start = min(starts)
    end = text.rfind("}" if text[start] == "{" else "]")
    return json.loads(text[start: end + 1])


def ask(system: str, payload, max_tokens: int = 16_000, as_json: bool = False, model: str = MODEL):
    """One call: ``system`` prompt + ``payload`` (str, or anything JSON-serialisable)."""
    content = payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=str)
    resp = client().messages.create(model=model, max_tokens=max_tokens, system=system,
                                    messages=[{"role": "user", "content": content}])
    if resp.stop_reason == "max_tokens":
        raise RuntimeError(f"reply cut off at max_tokens={max_tokens}; raise it")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    return parse_json(text) if as_json else text
