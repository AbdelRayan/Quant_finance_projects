"""The AI layer of the rebalancer: words in, words out. No numbers are made up here.

1. ``parse_request``   client's plain-English instruction -> constraint spec (JSON), checked
                       by ``validate_spec`` before the optimiser sees it.
2. ``write_rationale`` computed proposal -> one sentence per trade + the client paragraph;
                       ``unsupported_numbers`` flags any number in the text that the
                       proposal does not contain.
3. ``full_llm_proposal`` + ``audit_llm_proposal``: the original one-shot prompt, where the
                       LLM does all the maths itself, and a code audit of its answer. Use it
                       to show why the split design is safer.

All calls need ``pip install anthropic`` and an API key (ANTHROPIC_API_KEY or ``ant auth login``).
"""
from __future__ import annotations

import json
import re

from . import rebalance as rb

MODEL = "claude-opus-5-5"

# The prompt as Abdel received it (one-shot: the LLM computes everything).
FULL_PROMPT = """You are a portfolio rebalancing assistant at a wealth management firm with fiduciary responsibility. You will receive (1) the current portfolio state JSON with positions, weights, sector exposures, factor exposures, and risk metrics, (2) a market data JSON with current prices, betas, and 90-day correlations, and (3) the user's natural-language constraint or objective. Output a complete rebalancing proposal as JSON. proposed_trades: array of objects with ticker, action (BUY/SELL), share_count, notional_usd, percent_of_portfolio_delta, and one-sentence rationale per trade. pre_post_metrics: a comparison object with expected_return, volatility, sharpe_ratio, sortino_ratio, max_drawdown_estimate, tracking_error_vs_benchmark, beta, and concentration_risk (top 5 holding %) showing both pre and post values. sector_exposures_pre_post with deltas vs benchmark. factor_exposures: growth, value, momentum, quality, low-vol, size factor tilts before and after. tax_impact_estimate: realized gains/losses by lot if cost basis data is provided, and a flag for any wash-sale risks. constraint_compliance_check: explicit verification that every user-stated constraint is satisfied, with the buffer to each constraint. execution_notes: order sequencing recommendation, liquidity flags for any thinly-traded names, and recommended order type per trade. one_paragraph_rationale: the explanation you would send the client. If any user constraint is mathematically infeasible, return a constraint_relaxation_proposal instead of forcing a bad trade."""

PARSE_PROMPT = """You turn a wealth-management client's plain-English rebalancing instruction into a machine-readable constraint spec. A separate optimiser computes the trades; you only translate.

Return only a JSON object, no prose, with any of these keys (omit what the client did not ask for):
{fields}
plus two keys that are always present:
  "assumptions": list of short strings, each an interpretation you had to make (e.g. "'big tech' read as the Technology sector"),
  "not_expressible": list of short strings for requests the keys above cannot capture.

Rules:
- Weights are fractions of the whole portfolio (25% -> 0.25). Money is in USD.
- Use only tickers and sector names from the lists below, spelled exactly.
- "Don't sell X" -> no_sell. "Get out of X" / "sell all X" -> sell_all. "No new money into X" -> no_buy.
- "Don't trade too much" with no number: do not invent a limit; record it in not_expressible.
- Never invent a constraint the client did not state.

Tickers held or available: {tickers}
Sectors: {sectors}
Current portfolio (for context only): {state}"""

RATIONALE_PROMPT = """You write client communications for a fiduciary wealth manager. You receive a rebalancing proposal whose every number was computed and checked by code. Write:
- "trade_rationales": an object mapping each ticker in proposed_trades to ONE plain-English sentence explaining that trade, based on its reason_tags.
- "one_paragraph_rationale": the paragraph sent to the client: what changes, why it serves their stated request, the risk change (volatility, beta, concentration), the tax cost, and anything they should know (wash-sale flags, thinly traded names that take several days).

Rules: use only numbers that appear in the proposal (rounding is fine). No jargon without a short gloss. No promises about future returns. Return only the JSON object."""


def _client():
    import anthropic  # optional dependency
    return anthropic.Anthropic()


def _ask(system: str, user: str, max_tokens: int = 16000, effort: str = "medium") -> dict:
    """One Claude call that must return a JSON object."""
    msg = _client().beta.messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",   # re-run elsewhere if declined
    )
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Reply was cut off; raise max_tokens")
    text = "".join(b.text for b in msg.content if b.type == "text")
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(text)


# ---------------------------------------------------------------- 1. words -> spec
def parse_request(request: str, book: rb.Book, state: dict) -> dict:
    system = PARSE_PROMPT.format(
        fields="\n".join(f'  "{k}": {v}' for k, v in rb.SPEC_FIELDS.items()),
        tickers=", ".join(book.tickers),
        sectors=", ".join(sorted(set(book.securities["sector"])) + ["Cash"]),
        state=json.dumps({k: state[k] for k in ("total_value_usd", "positions", "sector_exposures", "risk_metrics")},
                         default=rb.to_jsonable))
    return _ask(system, request, effort="high")


def validate_spec(spec: dict, book: rb.Book) -> list[str]:
    """Problems that would make the optimiser misread the spec (empty list = fine)."""
    errs = []
    allowed = set(rb.SPEC_FIELDS) | {"assumptions", "not_expressible"}
    sectors = set(book.securities["sector"]) | {"Cash"}
    for k in set(spec) - allowed:
        errs.append(f"unknown key {k!r}")
    for k in ("no_sell", "no_buy", "sell_all"):
        for t in spec.get(k) or []:
            if t not in book.tickers:
                errs.append(f"{k}: unknown ticker {t!r}")
    for k in ("position_caps", "position_floors"):
        for t, v in (spec.get(k) or {}).items():
            if t not in book.tickers:
                errs.append(f"{k}: unknown ticker {t!r}")
            if not 0 <= v <= 1:
                errs.append(f"{k}.{t}: weight {v} outside 0..1")
    for k in ("sector_caps", "sector_floors"):
        for s, v in (spec.get(k) or {}).items():
            if s not in sectors:
                errs.append(f"{k}: unknown sector {s!r}")
            if not 0 <= v <= 1:
                errs.append(f"{k}.{s}: weight {v} outside 0..1")
    for k in ("max_single_stock_weight", "min_cash_weight", "max_cash_weight", "max_turnover",
              "max_volatility", "max_tracking_error"):
        v = spec.get(k)
        if v is not None and not 0 <= v <= 1:
            errs.append(f"{k}: {v} should be a fraction between 0 and 1 (did the percent sign survive?)")
    if spec.get("objective") not in (None, "track_benchmark", "min_volatility"):
        errs.append(f"objective {spec['objective']!r} not supported")
    if set(spec.get("no_sell") or []) & set(spec.get("sell_all") or []):
        errs.append("a ticker is both no_sell and sell_all")
    return errs


def optimiser_spec(spec: dict) -> dict:
    """Drop the explanation keys before the spec goes to the optimiser."""
    return {k: v for k, v in spec.items() if k in rb.SPEC_FIELDS and v not in (None, [], {})}


# ---------------------------------------------------------------- 2. proposal -> words
def _facts(proposal: dict) -> dict:
    keep = ("request", "portfolio_value_usd", "proposed_trades", "pre_post_metrics", "top5_holdings",
            "tax_impact_estimate", "constraint_compliance_check", "execution_notes", "constraint_relaxation_proposal")
    return {k: proposal[k] for k in keep if k in proposal}


def write_rationale(proposal: dict) -> dict:
    out = _ask(RATIONALE_PROMPT, json.dumps(_facts(proposal), default=rb.to_jsonable), effort="medium")
    for t in proposal.get("proposed_trades", []):
        t["rationale"] = out.get("trade_rationales", {}).get(t["ticker"], t["rationale"])
    proposal["one_paragraph_rationale"] = out.get("one_paragraph_rationale", proposal["one_paragraph_rationale"])
    proposal["unsupported_numbers"] = unsupported_numbers(
        proposal["one_paragraph_rationale"] + " " + " ".join(t["rationale"] for t in proposal.get("proposed_trades", [])),
        proposal)
    return proposal


def _numbers_in(obj) -> list[float]:
    if isinstance(obj, dict):
        return [x for v in obj.values() for x in _numbers_in(v)]
    if isinstance(obj, list):
        return [x for v in obj for x in _numbers_in(v)]
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        return [float(obj)]
    return []


def unsupported_numbers(text: str, proposal: dict) -> list[str]:
    """Numbers quoted in the text that match nothing in the proposal (as value, %, or $k)."""
    facts = _numbers_in(_facts(proposal)) + _numbers_in(proposal.get("weights", {}))
    cands = {abs(f) for f in facts} | {abs(f) * 100 for f in facts}
    bad = []
    for m in re.finditer(r"\$?(\d[\d,]*\.?\d*)\s*(%|k|K|m|M|million)?", text):
        raw, unit = m.group(1).replace(",", ""), m.group(2)
        try:
            v = float(raw)
        except ValueError:
            continue
        if unit in ("k", "K"):
            v *= 1e3
        elif unit in ("m", "M", "million"):
            v *= 1e6
        if v < 10 and unit is None and "." not in raw:
            continue   # small counts ("five holdings", "2 days") are not checked
        tol = lambda c: max(abs(c) * 0.02, 0.06 if v < 100 else 0)
        if not any(abs(v - c) <= tol(c) for c in cands):
            bad.append(m.group(0).strip())
    return bad


# ---------------------------------------------------------------- 3. one-shot prompt + audit
def full_llm_proposal(state: dict, market: dict, request: str) -> dict:
    user = (f"(1) PORTFOLIO STATE\n{json.dumps(state, default=rb.to_jsonable)}\n\n"
            f"(2) MARKET DATA\n{json.dumps(market, default=rb.to_jsonable)}\n\n(3) CLIENT\n{request}")
    return _ask(FULL_PROMPT + "\nReturn only the JSON object.", user, max_tokens=32000, effort="high")


def audit_llm_proposal(out: dict, book: rb.Book, rm: rb.RiskModel, spec: dict) -> dict:
    """Recompute the LLM's one-shot proposal with code: do its trades add up, and do they
    really meet the constraints it says they meet?"""
    import pandas as pd

    px = book.last
    problems, rows = [], []
    for t in out.get("proposed_trades", []):
        tk = t.get("ticker")
        if tk not in book.tickers:
            problems.append(f"unknown ticker {tk!r}")
            continue
        n = int(round(float(t.get("share_count", 0))))
        implied = n * float(px[tk])
        if abs(implied - float(t.get("notional_usd", 0))) > max(0.01 * implied, 50):
            problems.append(f"{tk}: {n} shares x ${px[tk]:.2f} = ${implied:,.0f}, not ${float(t['notional_usd']):,.0f}")
        rows.append({"ticker": tk, "action": t.get("action", "").upper(), "share_count": n, "price": float(px[tk]),
                     "notional_usd": implied})
    trades = pd.DataFrame(rows, columns=["ticker", "action", "share_count", "price", "notional_usd"])
    held = rb.shares_held(book)
    for r in trades.itertuples():
        if r.action == "SELL" and r.share_count > held[r.ticker]:
            problems.append(f"{r.ticker}: sells {r.share_count} shares but only {int(held[r.ticker])} are held")
    sh, cash = rb.post_holdings(book, trades)
    if cash < -1:
        problems.append(f"cash goes negative: ${cash:,.0f}")
    w_pre, w_post = rb.weights(book), rb.weights(book, sh.clip(lower=0), cash)
    lots = rb._lot_table(book).set_index("lot_id").iloc[0:0].assign(shares_sold=[])
    checks = rb.compliance(book, rm, spec, w_pre, w_post, lots, trades)
    true_post = rb.metrics(book, rm, w_post)
    claimed = {k: (v.get("post") if isinstance(v, dict) else None) for k, v in out.get("pre_post_metrics", {}).items()}
    return {"arithmetic_problems": problems, "compliance_recomputed": checks,
            "constraints_really_met": all(c["satisfied"] for c in checks if c["unit"] != "usd"),
            "metrics_claimed_vs_code": {k: {"claimed": claimed.get(k), "code": true_post[k]}
                                        for k in true_post if k != "top5_holdings"}}
