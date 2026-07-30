# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from database.models import RewardRule
from tools.calculator import calculate_reward


def make_rule(**overrides) -> RewardRule:
    defaults = dict(
        card_name="Test Card",
        spend_category="flights",
        reward_type="points",
        reward_rate=5,
        reward_base=100,
        reward_unit="points per Rs.100",
        monthly_cap=None,
        annual_cap=None,
        exclusion_flag=False,
        milestone_condition=None,
        confidence_score=1.0,
    )
    defaults.update(overrides)
    return RewardRule(**defaults)


def test_points_calculation_matches_spec_example():
    # Spec example: Rs.50,000 spend, 5 points per Rs.100, point value Rs.1 -> Rs.2,500
    rule = make_rule(reward_rate=5, reward_base=100)
    result = calculate_reward(50_000, rule, point_value_inr=1.0)
    assert result.raw_points_or_percent == 2500
    assert result.reward_value_inr == 2500
    assert result.effective_return_pct == 5.0
    assert result.cap_applied is False
    assert result.excluded is False


def test_points_calculation_respects_monthly_cap():
    rule = make_rule(reward_rate=5, reward_base=100, monthly_cap=1000)
    result = calculate_reward(50_000, rule, point_value_inr=1.0)
    assert result.raw_points_or_percent == 2500
    assert result.cap_applied is True
    assert result.reward_value_inr == 1000  # capped


def test_cashback_calculation():
    rule = make_rule(reward_type="cashback", reward_rate=5, reward_unit="% cashback")
    result = calculate_reward(50_000, rule, point_value_inr=1.0)
    assert result.reward_value_inr == 2500
    assert result.effective_return_pct == 5.0


def test_cashback_respects_cap():
    rule = make_rule(reward_type="cashback", reward_rate=5, reward_unit="% cashback", monthly_cap=1000)
    result = calculate_reward(50_000, rule, point_value_inr=1.0)
    assert result.cap_applied is True
    assert result.reward_value_inr == 1000


def test_excluded_category_returns_zero():
    rule = make_rule(exclusion_flag=True, reward_rate=0)
    result = calculate_reward(25_000, rule, point_value_inr=1.0)
    assert result.excluded is True
    assert result.reward_value_inr == 0.0


def test_zero_spend_does_not_divide_by_zero():
    rule = make_rule()
    result = calculate_reward(0, rule, point_value_inr=1.0)
    assert result.reward_value_inr == 0.0
    assert result.effective_return_pct == 0.0
