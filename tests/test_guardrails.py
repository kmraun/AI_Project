# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from agents.guardrails import check_answer, check_transfer_answer

CARD_RESULTS = [
    {
        "card_name": "Axis Bank Atlas", "excluded": False, "reward_value_inr": 2500.0,
        "raw_points_or_percent": 2500, "cap_applied": False, "cap_value": 20000,
        "reward_unit": "EDGE Miles per Rs.100", "milestone_condition": None,
    },
    {
        "card_name": "Amex Platinum Travel", "excluded": True, "reward_value_inr": 0,
        "raw_points_or_percent": 0, "cap_applied": False, "cap_value": None,
        "reward_unit": "", "milestone_condition": None,
    },
]


def test_grounded_answer_passes_all_checks():
    answer = (
        "Recommended card: Axis Bank Atlas. Estimated reward value: Rs.2500.\n"
        "Amex Platinum Travel is excluded for this category.\n"
        "Confidence: High. Please verify current terms with the issuer."
    )
    report = check_answer(answer, CARD_RESULTS, spend_amount=50000)
    assert report.passed is True
    assert report.notices == []


def test_answer_missing_card_name_fails_cites_evidence():
    answer = "You should use the best travel card. Confidence: High. Verify with issuer."
    report = check_answer(answer, CARD_RESULTS, spend_amount=50000)
    assert report.checks["cites_evidence"] is False
    assert report.passed is False


def test_answer_with_invented_number_fails_numeric_traceability():
    answer = (
        "Recommended card: Axis Bank Atlas. Estimated reward value: Rs.9999.\n"
        "Amex Platinum Travel is excluded. Confidence: High. Verify with issuer."
    )
    report = check_answer(answer, CARD_RESULTS, spend_amount=50000)
    assert report.checks["numeric_traceability"] is False


def test_answer_missing_confidence_fails():
    answer = "Recommended card: Axis Bank Atlas. Rs.2500. Amex excluded. Verify with issuer."
    report = check_answer(answer, CARD_RESULTS, spend_amount=50000)
    assert report.checks["has_confidence_level"] is False


def test_answer_missing_disclaimer_fails():
    answer = "Recommended card: Axis Bank Atlas. Rs.2500. Amex excluded. Confidence: High."
    report = check_answer(answer, CARD_RESULTS, spend_amount=50000)
    assert report.checks["has_disclaimer"] is False


def test_says_insufficient_information_satisfies_evidence_and_exclusion_checks():
    answer = "I do not have enough information to recommend a card for this category."
    report = check_answer(answer, CARD_RESULTS, spend_amount=50000)
    assert report.checks["cites_evidence"] is True
    assert report.checks["mentions_exclusions"] is True


def test_no_card_results_skips_numeric_check():
    report = check_answer("Please clarify your spend amount. Confidence: Low.", [], spend_amount=None)
    assert report.checks["numeric_traceability"] is True


def test_numbers_cited_only_in_rag_chunks_are_still_traceable():
    """A number the LLM quotes from a retrieved RAG chunk (not mirrored in the
    structured milestone_condition field) must count as grounded, not invented."""
    card_results = [
        {
            "card_name": "Axis Bank Atlas", "excluded": False, "reward_value_inr": 0,
            "raw_points_or_percent": 2, "cap_applied": False, "cap_value": None,
            "reward_unit": "EDGE Miles per Rs.100", "milestone_condition": None,
            "citations": ["Axis Bank Atlas p.1: Spend Rs. 3,00,000 in a calendar quarter: bonus 2,500 EDGE Miles."],
        },
    ]
    answer = (
        "Axis Bank Atlas: 2 EDGE Miles per Rs.100 on dining. Milestone: spend Rs.3,00,000/quarter "
        "for a bonus. Confidence: Medium. Please verify with the issuer."
    )
    report = check_answer(answer, card_results, spend_amount=None)
    assert report.checks["numeric_traceability"] is True


def test_insufficient_information_answer_does_not_require_confidence_or_disclaimer():
    """A short, honest refusal (e.g. every card excludes fuel) is not a
    recommendation and shouldn't be flagged for lacking a confidence level
    or issuer-verification disclaimer it was never meant to have."""
    answer = (
        "I do not have enough information to recommend a card for the 'fuel' category "
        "— no reward rule was found in the retrieved card documents for any known card."
    )
    report = check_answer(answer, [], spend_amount=3000)
    assert report.passed is True
    assert report.notices == []


TRANSFER_OPTIONS = [
    {
        "partner_name": "HDFC Diners Club Black -> Marriott Bonvoy", "partner_type": "hotel",
        "transfer_ratio": "3:1", "estimated_value_inr": 13333.33, "notes": "within transfer limits",
    },
]


def test_transfer_answer_citing_partner_passes():
    answer = (
        "HDFC Diners Club Black transfers to Marriott Bonvoy at a 3:1 ratio, yielding ~13,333.33 points. "
        "Confidence: High. Please verify current terms with the issuer."
    )
    report = check_transfer_answer(answer, TRANSFER_OPTIONS)
    assert report.passed is True


def test_transfer_answer_not_citing_partner_fails():
    answer = "Your best option gives you great value. Confidence: High. Verify with issuer."
    report = check_transfer_answer(answer, TRANSFER_OPTIONS)
    assert report.checks["cites_evidence"] is False
    assert report.passed is False


def test_transfer_insufficient_information_does_not_require_confidence_or_disclaimer():
    answer = (
        "I do not have enough information to suggest a transfer route — no matching "
        "transfer partners were found for the stated goal among the retrieved card data."
    )
    report = check_transfer_answer(answer, [])
    assert report.passed is True
    assert report.notices == []
