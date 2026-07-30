# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from database.models import RewardRule
from tools.rule_validator import validate_rule, validate_rules


def make_rule(confidence_score=1.0) -> RewardRule:
    return RewardRule(
        card_name="Test Card", spend_category="flights", reward_type="points",
        reward_rate=5, reward_base=100, reward_unit="points per Rs.100",
        monthly_cap=None, annual_cap=None, exclusion_flag=False,
        milestone_condition=None, confidence_score=confidence_score,
    )


def test_missing_rule_is_invalid():
    result = validate_rule("Test Card", None)
    assert result.is_valid is False
    assert "no structured reward rule" in result.reason.lower()


def test_present_high_confidence_rule_is_valid():
    result = validate_rule("Test Card", make_rule(confidence_score=1.0))
    assert result.is_valid is True
    assert result.reason is None


def test_low_confidence_rule_is_invalid():
    result = validate_rule("Test Card", make_rule(confidence_score=0.2), min_confidence=0.5)
    assert result.is_valid is False
    assert "low confidence" in result.reason.lower()


def test_validate_rules_batch():
    rules_by_card = {"Card A": make_rule(1.0), "Card B": None, "Card C": make_rule(0.1)}
    results = validate_rules(rules_by_card, min_confidence=0.5)
    valid_map = {r.card_name: r.is_valid for r in results}
    assert valid_map == {"Card A": True, "Card B": False, "Card C": False}
