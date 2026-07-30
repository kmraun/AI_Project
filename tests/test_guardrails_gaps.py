# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Targeted tests proving each guardrail check actually FIRES on a violation,
not just that a well-formed answer passes (already covered in
test_guardrails.py). Written after live testing surfaced real gaps:
- mentions_caps / mentions_exclusions had no failing-case test at all.
- mentions_effective_date is a new check with zero test coverage.
- The qualitative-judge boilerplate post-filter (_is_policy_boilerplate) has
  no test proving it strips false positives without also swallowing real
  invented claims.
"""

from agents.guardrails import check_answer, check_qualitative_claims, _is_policy_boilerplate

CARD_WITH_CAP = {
    "card_name": "Axis Bank Atlas", "excluded": False, "reward_value_inr": 20000.0,
    "raw_points_or_percent": 25000, "cap_applied": True, "cap_value": 20000.0,
    "reward_unit": "EDGE Miles per Rs.100", "milestone_condition": None, "effective_date": None,
}

CARD_EXCLUDED = {
    "card_name": "Amex Platinum Travel", "excluded": True, "reward_value_inr": 0,
    "raw_points_or_percent": 0, "cap_applied": False, "cap_value": None,
    "reward_unit": "", "milestone_condition": None, "effective_date": None,
}

CARD_WITH_DATE = {
    "card_name": "HDFC Infinia", "excluded": False, "reward_value_inr": 3330.0,
    "raw_points_or_percent": 3330, "cap_applied": False, "cap_value": None,
    "reward_unit": "Reward Points per Rs.150", "milestone_condition": None,
    "effective_date": "2026-04-01",
}


# ---------------------------------------------------------------------------
# mentions_caps
# ---------------------------------------------------------------------------

def test_cap_applied_but_not_mentioned_fails():
    answer = (
        "Recommended card: Axis Bank Atlas. Estimated reward value: Rs.20000. "
        "Confidence: High. Please verify with the issuer."
    )
    report = check_answer(answer, [CARD_WITH_CAP], spend_amount=500000)
    assert report.checks["mentions_caps"] is False
    assert report.passed is False
    assert any("cap" in n.lower() for n in report.notices)


def test_cap_applied_and_mentioned_passes():
    answer = (
        "Recommended card: Axis Bank Atlas. Estimated reward value: Rs.20000 (monthly cap applied). "
        "Confidence: High. Please verify with the issuer."
    )
    report = check_answer(answer, [CARD_WITH_CAP], spend_amount=500000)
    assert report.checks["mentions_caps"] is True


# ---------------------------------------------------------------------------
# mentions_exclusions
# ---------------------------------------------------------------------------

def test_excluded_card_not_mentioned_fails():
    answer = (
        "Recommended card: Axis Bank Atlas. Estimated reward value: Rs.2500. "
        "Confidence: High. Please verify with the issuer."
    )
    report = check_answer(
        answer,
        [{**CARD_WITH_CAP, "cap_applied": False, "cap_value": None}, CARD_EXCLUDED],
        spend_amount=50000,
    )
    assert report.checks["mentions_exclusions"] is False
    assert report.passed is False


def test_excluded_card_mentioned_passes():
    answer = (
        "Recommended card: Axis Bank Atlas. Estimated reward value: Rs.2500. "
        "Amex Platinum Travel is excluded for this category. Confidence: High. Verify with issuer."
    )
    report = check_answer(
        answer,
        [{**CARD_WITH_CAP, "cap_applied": False, "cap_value": None}, CARD_EXCLUDED],
        spend_amount=50000,
    )
    assert report.checks["mentions_exclusions"] is True


# ---------------------------------------------------------------------------
# mentions_effective_date (new check)
# ---------------------------------------------------------------------------

def test_effective_date_available_but_not_mentioned_fails():
    answer = (
        "Recommended card: HDFC Infinia. Estimated reward value: Rs.3330. "
        "Confidence: High. Please verify with the issuer."
    )
    report = check_answer(answer, [CARD_WITH_DATE], spend_amount=100000)
    assert report.checks["mentions_effective_date"] is False
    assert report.passed is False
    assert any("effective date" in n.lower() for n in report.notices)


def test_effective_date_mentioned_passes():
    answer = (
        "Recommended card: HDFC Infinia. Estimated reward value: Rs.3330. "
        "Document effective date: 2026-04-01. Confidence: High. Please verify with the issuer."
    )
    report = check_answer(answer, [CARD_WITH_DATE], spend_amount=100000)
    assert report.checks["mentions_effective_date"] is True


def test_no_effective_date_available_does_not_require_mention():
    card_no_date = {**CARD_WITH_DATE, "effective_date": None}
    answer = "Recommended card: HDFC Infinia. Rs.3330. Confidence: High. Verify with issuer."
    report = check_answer(answer, [card_no_date], spend_amount=100000)
    assert report.checks["mentions_effective_date"] is True


# ---------------------------------------------------------------------------
# Qualitative-judge boilerplate post-filter (_is_policy_boilerplate)
# ---------------------------------------------------------------------------

def test_boilerplate_matcher_catches_irreversibility_phrasing():
    assert _is_policy_boilerplate(
        "Point transfers are usually irreversible. Once transferred you generally cannot "
        "convert them back to statement credits or cashback."
    )


def test_boilerplate_matcher_catches_disclaimer_phrasing():
    assert _is_policy_boilerplate("This does not constitute certified or official financial advice.")
    assert _is_policy_boilerplate("Please verify current terms with the card issuer.")
    assert _is_policy_boilerplate("Confidence Level: High")


def test_boilerplate_matcher_does_not_catch_real_invented_claims():
    """The filter must be narrow enough that it never swallows an actual
    hallucinated benefit/partner claim, or the qualitative judge becomes
    useless."""
    assert not _is_policy_boilerplate("This card also gives free unlimited airport lounge access worldwide.")
    assert not _is_policy_boilerplate("HDFC Infinia transfers to Etihad Guest at a 2:1 ratio.")


class _FakeStructuredLLM:
    """Stands in for llm.with_structured_output(...) — returns a canned
    result without any network/API call, so the post-filter logic can be
    tested deterministically."""

    def __init__(self, result):
        self._result = result

    def invoke(self, _messages):
        return self._result


class _FakeLLM:
    def __init__(self, result):
        self._result = result

    def with_structured_output(self, _schema):
        return _FakeStructuredLLM(self._result)


class _FakeQualitativeResult:
    def __init__(self, has_unsupported_claims, unsupported_claims):
        self.has_unsupported_claims = has_unsupported_claims
        self.unsupported_claims = unsupported_claims


def test_qualitative_check_filters_boilerplate_even_if_judge_flags_it():
    """Reproduces the exact live bug: the LLM judge (mis)flags a generic
    irreversibility disclaimer as an unsupported claim. The post-filter
    should strip it out regardless of what the judge returned."""
    fake_result = _FakeQualitativeResult(
        has_unsupported_claims=True,
        unsupported_claims=[
            "Point transfers are usually irreversible and cannot be converted back to cashback."
        ],
    )
    report = check_qualitative_claims("some answer", "some evidence", _FakeLLM(fake_result))
    assert report.passed is True
    assert report.notices == []


def test_qualitative_check_still_reports_real_unsupported_claims():
    """A genuine invented claim mixed in alongside boilerplate must still
    surface — the filter should only remove the boilerplate entry."""
    fake_result = _FakeQualitativeResult(
        has_unsupported_claims=True,
        unsupported_claims=[
            "Point transfers are usually irreversible.",
            "This card also includes free airport lounge access worldwide.",
        ],
    )
    report = check_qualitative_claims("some answer", "some evidence", _FakeLLM(fake_result))
    assert report.passed is False
    assert len(report.notices) == 1
    assert "lounge access" in report.notices[0]
