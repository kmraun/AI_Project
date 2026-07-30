# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Calculator tool: turns a (spend_amount, reward_rule, point_value) triple into a
grounded, deterministic reward calculation. The agent must call this instead of
doing reward math inside the LLM response (per spec Section "Layer 4: Tool Use").
"""

import math
from dataclasses import dataclass

from database.models import RewardRule


@dataclass
class CalculationResult:
    card_name: str
    spend_category: str
    spend_amount: float
    reward_type: str  # points | cashback
    raw_points_or_percent: float
    cap_applied: bool
    cap_value: float | None
    reward_value_inr: float
    effective_return_pct: float
    excluded: bool
    milestone_condition: str | None
    reward_unit: str


def calculate_reward(
    spend_amount: float,
    rule: RewardRule,
    point_value_inr: float = 1.0,
) -> CalculationResult:
    """Compute reward value for a single card + category + spend amount.

    - reward_type == "points": reward_rate points earned per reward_base rupees spent,
      converted to INR at point_value_inr. monthly_cap (if set) caps POINTS earned.
    - reward_type == "cashback": reward_rate is a percentage of spend. monthly_cap
      (if set) caps the CASHBACK VALUE IN RUPEES.
    """
    if rule.exclusion_flag or rule.reward_rate == 0:
        return CalculationResult(
            card_name=rule.card_name,
            spend_category=rule.spend_category,
            spend_amount=spend_amount,
            reward_type=rule.reward_type,
            raw_points_or_percent=0,
            cap_applied=False,
            cap_value=rule.monthly_cap,
            reward_value_inr=0.0,
            effective_return_pct=0.0,
            excluded=True,
            milestone_condition=rule.milestone_condition,
            reward_unit=rule.reward_unit,
        )

    if rule.reward_type == "points":
        raw_points = math.floor(spend_amount / rule.reward_base) * rule.reward_rate
        cap_applied = rule.monthly_cap is not None and raw_points > rule.monthly_cap
        effective_points = min(raw_points, rule.monthly_cap) if rule.monthly_cap is not None else raw_points
        reward_value_inr = effective_points * point_value_inr

        return CalculationResult(
            card_name=rule.card_name,
            spend_category=rule.spend_category,
            spend_amount=spend_amount,
            reward_type="points",
            raw_points_or_percent=raw_points,
            cap_applied=cap_applied,
            cap_value=rule.monthly_cap,
            reward_value_inr=reward_value_inr,
            effective_return_pct=round((reward_value_inr / spend_amount) * 100, 2) if spend_amount else 0.0,
            excluded=False,
            milestone_condition=rule.milestone_condition,
            reward_unit=rule.reward_unit,
        )

    if rule.reward_type == "cashback":
        raw_value = spend_amount * (rule.reward_rate / 100)
        cap_applied = rule.monthly_cap is not None and raw_value > rule.monthly_cap
        reward_value_inr = min(raw_value, rule.monthly_cap) if rule.monthly_cap is not None else raw_value

        return CalculationResult(
            card_name=rule.card_name,
            spend_category=rule.spend_category,
            spend_amount=spend_amount,
            reward_type="cashback",
            raw_points_or_percent=rule.reward_rate,
            cap_applied=cap_applied,
            cap_value=rule.monthly_cap,
            reward_value_inr=reward_value_inr,
            effective_return_pct=round((reward_value_inr / spend_amount) * 100, 2) if spend_amount else 0.0,
            excluded=False,
            milestone_condition=rule.milestone_condition,
            reward_unit=rule.reward_unit,
        )

    raise ValueError(f"Unknown reward_type: {rule.reward_type}")
