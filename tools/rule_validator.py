# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Rule validation tool (spec Section 9, LangGraph node 5 "Rule Validation Node":
"Checks whether retrieved rules are strong enough. If no reliable rule is
found, the agent should not guess.").

This runs after retrieval and before calculation: for each card, it decides
whether the structured RewardRule found is reliable enough to calculate a
reward value from, or whether the agent should say it doesn't have enough
information instead of guessing.
"""

from dataclasses import dataclass

from database.models import RewardRule

MIN_CONFIDENCE = 0.5


@dataclass
class RuleValidationResult:
    card_name: str
    is_valid: bool
    reason: str | None  # populated when is_valid is False


def validate_rule(card_name: str, rule: RewardRule | None, min_confidence: float = MIN_CONFIDENCE) -> RuleValidationResult:
    if rule is None:
        return RuleValidationResult(
            card_name=card_name, is_valid=False,
            reason="No structured reward rule was found for this card/category — do not guess a rate.",
        )
    if rule.confidence_score is not None and rule.confidence_score < min_confidence:
        return RuleValidationResult(
            card_name=card_name, is_valid=False,
            reason=f"Retrieved rule has low confidence ({rule.confidence_score:.2f} < {min_confidence}) — "
                   "treat as unreliable rather than guessing.",
        )
    return RuleValidationResult(card_name=card_name, is_valid=True, reason=None)


def validate_rules(rules_by_card: dict[str, RewardRule | None], min_confidence: float = MIN_CONFIDENCE) -> list[RuleValidationResult]:
    return [validate_rule(card_name, rule, min_confidence) for card_name, rule in rules_by_card.items()]
