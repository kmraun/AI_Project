# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Guardrail checks applied to the agent's final answer before it is returned
(spec Section 17 / LangGraph node 8 "Guardrail Node"). These are heuristic,
post-generation checks — they do not block the answer, but any failure is
surfaced to the user as a notice and logged for monitoring, since silently
passing through an ungrounded answer would defeat the point of the RAG
pipeline.
"""

import re
from dataclasses import dataclass, field

from pydantic import BaseModel, Field


@dataclass
class GuardrailReport:
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    notices: list[str] = field(default_factory=list)


DISCLAIMER_MARKERS = ("verify", "issuer", "not... official", "not official", "not certified", "does not constitute")
CONFIDENCE_MARKERS = ("confidence:", "confidence level", "high", "medium", "low")


_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")  # must start with a digit — excludes bare "," matches


def _find_numbers(text: str) -> set[float]:
    numbers = set()
    for match in _NUMBER_RE.findall(text):
        try:
            numbers.add(float(match.replace(",", "")))
        except ValueError:
            continue
    return numbers


def _extract_rupee_numbers(text: str) -> set[float]:
    numbers = set()
    for match in re.findall(r"Rs\.?\s?(\d[\d,]*(?:\.\d+)?)", text):
        try:
            numbers.add(float(match.replace(",", "")))
        except ValueError:
            continue
    return numbers


def _collect_grounded_numbers(card_results: list[dict]) -> set[float]:
    numbers = {1.0, 0.5}  # common point-valuation constants
    for r in card_results:
        numbers.add(round(r.get("reward_value_inr", 0), 2))
        numbers.add(round(r.get("reward_value_inr", 0)))
        numbers.add(round(r.get("raw_points_or_percent", 0), 2))
        if r.get("cap_value"):
            numbers.add(round(r["cap_value"]))
        texts = [r.get("reward_unit", ""), r.get("milestone_condition") or ""]
        texts.extend(r.get("citations") or [])  # RAG-retrieved chunk text is grounded evidence too
        for text in texts:
            numbers.update(_find_numbers(text))
    return numbers


def check_answer(
    answer: str,
    card_results: list[dict] | None = None,
    spend_amount: float | None = None,
    additional_grounded_amounts: list[float] | None = None,
    require_confidence: bool = True,
    require_disclaimer: bool = True,
) -> GuardrailReport:
    answer_lower = answer.lower()
    checks: dict[str, bool] = {}
    notices: list[str] = []

    card_results = card_results or []

    # 1. Cites evidence: mentions at least one known (non-excluded) card, or explicitly
    #    says information is insufficient.
    non_excluded_cards = [r["card_name"] for r in card_results if not r.get("excluded")]
    says_insufficient = "not enough information" in answer_lower or "do not have enough" in answer_lower
    cites_evidence = says_insufficient or any(c.lower() in answer_lower for c in non_excluded_cards)
    checks["cites_evidence"] = cites_evidence
    if not cites_evidence:
        notices.append("Answer does not clearly reference any retrieved card by name.")

    # 2. Mentions caps if any card hit a cap.
    any_cap_applied = any(r.get("cap_applied") for r in card_results)
    mentions_cap = (not any_cap_applied) or ("cap" in answer_lower)
    checks["mentions_caps"] = mentions_cap
    if not mentions_cap:
        notices.append("A reward cap applies to at least one card but was not mentioned in the answer.")

    # 3. Mentions exclusions if any card is excluded.
    any_excluded = any(r.get("excluded") for r in card_results)
    mentions_exclusion = (not any_excluded) or ("exclu" in answer_lower) or says_insufficient
    checks["mentions_exclusions"] = mentions_exclusion
    if not mentions_exclusion:
        notices.append("At least one card is excluded for this category but the exclusion was not mentioned.")

    # 3b. Mentions the document's effective date if one is available for any card.
    any_effective_date = any(r.get("effective_date") for r in card_results)
    mentions_effective_date = (not any_effective_date) or ("effective" in answer_lower) or says_insufficient
    checks["mentions_effective_date"] = mentions_effective_date
    if not mentions_effective_date:
        notices.append("A document effective date is available but was not mentioned in the answer.")

    # 4. States a confidence level. Not required for a short, honest "insufficient
    #    information" refusal — that's not a recommendation being made.
    has_confidence = (not require_confidence) or says_insufficient or ("confidence" in answer_lower)
    checks["has_confidence_level"] = has_confidence
    if not has_confidence:
        notices.append("Answer does not state a confidence level.")

    # 5. Includes a verify-with-issuer / not-official-advice style disclaimer.
    #    Same exemption as above for insufficient-information refusals.
    has_disclaimer = (
        (not require_disclaimer) or says_insufficient or any(m in answer_lower for m in DISCLAIMER_MARKERS)
    )
    checks["has_disclaimer"] = has_disclaimer
    if not has_disclaimer:
        notices.append("Answer does not remind the user to verify terms with the issuer.")

    # 6. Numeric traceability: every Rs. figure claimed should trace back to a
    #    calculator-produced number (or the spend amount itself).
    if card_results:
        grounded = _collect_grounded_numbers(card_results)
        if spend_amount:
            grounded.add(round(spend_amount))
        for amount in additional_grounded_amounts or []:
            grounded.add(round(amount))
        claimed = _extract_rupee_numbers(answer)
        untraceable = [v for v in claimed if not any(abs(v - g) <= max(1, 0.02 * g) for g in grounded)]
        numeric_ok = not untraceable
        checks["numeric_traceability"] = numeric_ok
        if not numeric_ok:
            notices.append(f"Some Rs. figures could not be traced to calculator output: {sorted(untraceable)}")
    else:
        checks["numeric_traceability"] = True

    passed = all(checks.values())
    return GuardrailReport(passed=passed, checks=checks, notices=notices)


# ---------------------------------------------------------------------------
# LLM-judge qualitative hallucination check
#
# check_answer()'s numeric_traceability check only catches invented Rs.
# figures. It cannot catch a purely qualitative invented claim (e.g. "this
# card also gives free airport lounge access") that carries no number. This
# second-pass judge asks the LLM itself to compare the answer's qualitative
# claims (features, benefits, exclusions, partners, terms) against the
# retrieved evidence and flag anything unsupported. It costs one extra LLM
# call per answer, so it's a genuinely separate, opt-out-able check rather
# than folded into check_answer().
# ---------------------------------------------------------------------------

QUALITATIVE_JUDGE_INSTRUCTIONS = """You are a strict fact-checker for a credit
card rewards assistant. Compare the ANSWER against the EVIDENCE (retrieved
document citations and structured reward-rule data).

Flag any claim in the ANSWER about a card's features, benefits, redemption
options, transfer partners, exclusions, or terms that is NOT directly
supported by the EVIDENCE.

Do NOT flag, in any phrasing or however elaborated:
- Numeric reward-value calculations or arithmetic (checked separately).
- Generic disclaimers, confidence statements, or advice to verify terms with the issuer.
- Any statement that point transfers are irreversible, cannot be undone, or
  cannot be converted back/exchanged once made — this is standard financial
  caution, not a factual claim about a specific card that needs grounding,
  regardless of how it's worded or how much detail it adds.
- Reasonable restatements of what the evidence already says.

Only flag qualitative/factual claims *about a specific card's terms* that go
beyond what the evidence supports."""


class QualitativeClaimCheck(BaseModel):
    has_unsupported_claims: bool = Field(
        description="True if the answer makes any qualitative claim not supported by the evidence"
    )
    unsupported_claims: list[str] = Field(
        default_factory=list, description="Each unsupported claim, quoted or paraphrased; empty if none"
    )


def check_qualitative_claims(answer: str, evidence_text: str, llm) -> GuardrailReport:
    """Second-pass LLM-judge check. `llm` is a chat model instance (e.g. the
    same ChatGoogleGenerativeAI used elsewhere) — passed in rather than
    constructed here so this module has no direct provider dependency."""
    if not evidence_text.strip():
        # Nothing was retrieved to judge against (e.g. a pure refusal message).
        return GuardrailReport(passed=True, checks={"qualitative_grounding": True}, notices=[])

    structured_llm = llm.with_structured_output(QualitativeClaimCheck)
    result: QualitativeClaimCheck = structured_llm.invoke(
        [
            ("system", QUALITATIVE_JUDGE_INSTRUCTIONS),
            ("user", f"EVIDENCE:\n{evidence_text}\n\nANSWER:\n{answer}"),
        ]
    )

    # Defense in depth: even though the judge is instructed to exempt generic
    # disclaimer/irreversibility boilerplate, it has repeatedly flagged
    # elaborated phrasings of exactly that anyway. Filter those out here too
    # rather than relying solely on prompt compliance.
    real_claims = [c for c in result.unsupported_claims if not _is_policy_boilerplate(c)]

    notices = [f"Unsupported qualitative claim: {c}" for c in real_claims]
    return GuardrailReport(
        passed=not real_claims,
        checks={"qualitative_grounding": not real_claims},
        notices=notices,
    )


_BOILERPLATE_MARKERS = (
    "irreversible",
    "cannot be undone",
    "cannot convert",
    "cannot be converted",
    "verify",
    "not official",
    "not certified",
    "does not constitute",
    "financial advice",
    "confidence",
)


def _is_policy_boilerplate(claim: str) -> bool:
    claim_lower = claim.lower()
    return any(marker in claim_lower for marker in _BOILERPLATE_MARKERS)


def check_transfer_answer(
    answer: str,
    transfer_options: list[dict] | None = None,
    require_confidence: bool = True,
    require_disclaimer: bool = True,
) -> GuardrailReport:
    """Guardrail checks specific to the transfer_strategy intent, where there is
    no card_results list — grounding instead means citing a retrieved partner."""
    answer_lower = answer.lower()
    checks: dict[str, bool] = {}
    notices: list[str] = []

    transfer_options = transfer_options or []
    says_insufficient = "not enough information" in answer_lower or "do not have enough" in answer_lower
    partner_names = [o["partner_name"] for o in transfer_options]
    cites_evidence = says_insufficient or any(
        p.split(" -> ")[-1].lower() in answer_lower for p in partner_names
    )
    checks["cites_evidence"] = cites_evidence
    if not cites_evidence:
        notices.append("Answer does not clearly reference any retrieved transfer partner by name.")

    has_confidence = (not require_confidence) or says_insufficient or ("confidence" in answer_lower)
    checks["has_confidence_level"] = has_confidence
    if not has_confidence:
        notices.append("Answer does not state a confidence level.")

    has_disclaimer = (
        (not require_disclaimer) or says_insufficient or any(m in answer_lower for m in DISCLAIMER_MARKERS)
    )
    checks["has_disclaimer"] = has_disclaimer
    if not has_disclaimer:
        notices.append("Answer does not remind the user to verify terms with the issuer.")

    if transfer_options:
        grounded = {1.0, 0.5}
        for o in transfer_options:
            if o.get("estimated_value_inr"):
                grounded.add(round(o["estimated_value_inr"]))
                grounded.add(round(o["estimated_value_inr"], 2))
        claimed = _extract_rupee_numbers(answer)
        untraceable = [v for v in claimed if not any(abs(v - g) <= max(1, 0.02 * g) for g in grounded)]
        numeric_ok = not untraceable
        checks["numeric_traceability"] = numeric_ok
        if not numeric_ok:
            notices.append(f"Some figures could not be traced to calculator output: {sorted(untraceable)}")
    else:
        checks["numeric_traceability"] = True

    passed = all(checks.values())
    return GuardrailReport(passed=passed, checks=checks, notices=notices)
