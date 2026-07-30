# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from typing import TypedDict


class CardCalcSummary(TypedDict):
    card_name: str
    excluded: bool
    reward_type: str
    reward_unit: str
    raw_points_or_percent: float
    cap_applied: bool
    cap_value: float | None
    reward_value_inr: float
    effective_return_pct: float
    milestone_condition: str | None
    effective_date: str | None
    citations: list[str]  # short "card_name p.N: snippet" strings


class CategorySpend(TypedDict):
    category: str
    amount: float


class CategoryResult(TypedDict):
    category: str
    amount: float
    card_results: list[CardCalcSummary]
    recommended_card: str | None


class TransferOption(TypedDict):
    partner_name: str
    partner_type: str
    transfer_ratio: str
    estimated_value_inr: float | None
    notes: str


class AgentState(TypedDict, total=False):
    query: str
    user_id: str | None
    point_value_inr: float

    profile: dict  # loaded from user_profiles (Stage 2 memory)

    intent: str  # single_transaction | monthly_optimization | transfer_strategy | card_comparison | missing_information
    intent_confidence: str

    # single_transaction / card_comparison
    spend_amount: float | None
    spend_category: str | None
    extraction_confidence: str
    missing_information: bool
    card_results: list[CardCalcSummary]
    recommended_card: str | None
    ranked_cards: list[str]  # populated by compare_cards_node, best-first

    # Set when the user names a specific redemption/transfer partner within an
    # otherwise single_transaction/card_comparison message (e.g. "...and want
    # Marriott points") — a card that earns the highest raw value but can't
    # actually reach that partner should not be silently recommended.
    redemption_partner: str | None
    redemption_partner_matches: list[dict]  # [{"card_name", "partner_name", "transfer_ratio", ...}]

    clarification_attempts: int
    clarification_exhausted: bool

    # monthly_optimization
    category_spends: list[CategorySpend]
    category_results: list[CategoryResult]

    # transfer_strategy
    transfer_points: float | None
    transfer_card: str | None
    transfer_goal: str | None  # hotel | flights | cashback | luxury_travel
    transfer_options: list[TransferOption]
    transfer_confirmed: bool

    clarification_question: str | None
    final_answer: str

    # Stage 3: guardrails + monitoring
    guardrail_passed: bool
    guardrail_notices: list[str]
    latency_ms: float
    token_usage: int | None
    node_timings: list[dict]  # [{"node": str, "label": str, "ms": float}, ...] — real per-node trace
    retrieved_evidence: list[dict]  # [{"card_name", "page_number", "distance", "text"}, ...] — real retrieval results for the Monitor view
