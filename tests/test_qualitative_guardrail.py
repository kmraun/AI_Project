# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Tests for the LLM-judge qualitative hallucination check
(agents.guardrails.check_qualitative_claims). These call the live LLM since
the check itself is LLM-based — there's no way to unit test the judge's
reasoning without invoking a model.
"""

from agents.guardrails import check_qualitative_claims
from agents.nodes import get_chat_model

EVIDENCE = (
    "Axis Bank Atlas: 5 EDGE Miles per Rs.100 milestone=Spend Rs.3,00,000 in a calendar quarter: "
    "bonus 2,500 EDGE Miles\n"
    "Axis Bank Atlas p.1: Flights (direct/airline website or Travel Edge portal): 5 EDGE Miles per Rs. 100"
)


def test_grounded_qualitative_answer_passes():
    answer = (
        "Recommended card: Axis Bank Atlas. It earns 5 EDGE Miles per Rs.100 on flight bookings, "
        "with a bonus at Rs.3,00,000 quarterly spend. Confidence: High. Please verify with the issuer."
    )
    report = check_qualitative_claims(answer, EVIDENCE, get_chat_model())
    assert report.passed is True


def test_invented_benefit_is_caught():
    answer = (
        "Recommended card: Axis Bank Atlas. This card also gives you free unlimited airport lounge "
        "access worldwide and a complimentary golf club membership. Confidence: High. Verify with issuer."
    )
    report = check_qualitative_claims(answer, EVIDENCE, get_chat_model())
    assert report.passed is False
    assert report.notices


def test_empty_evidence_short_circuits_without_llm_call():
    report = check_qualitative_claims("Some answer with no evidence to check against.", "", get_chat_model())
    assert report.passed is True
