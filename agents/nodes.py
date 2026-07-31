# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
import os
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from agents.gemini_keys import active_api_key, call_with_fallback
from agents.guardrails import GuardrailReport, check_answer, check_qualitative_claims, check_transfer_answer
from agents.prompts import (
    INTENT_CATEGORIES,
    INTENT_EXTRACTION_INSTRUCTIONS,
    MONTHLY_OPTIMIZATION_INSTRUCTIONS,
    NO_AMOUNT_INSTRUCTIONS,
    RECOMMENDATION_INSTRUCTIONS,
    SPEND_CATEGORIES,
    SYSTEM_PROMPT,
    TRANSFER_STRATEGY_INSTRUCTIONS,
)
from agents.state import AgentState, CardCalcSummary, CategoryResult, TransferOption
from database.user_profile import DEFAULT_USER_ID, get_or_create_profile, update_profile
from tools.calculator import calculate_reward
from tools.retriever import gather_category_data, get_transfer_partners
from tools.rule_validator import validate_rule
from tools.transfer_calculator import calculate_transfer

load_dotenv()


def get_chat_model(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=os.environ.get("CHAT_MODEL", "gemini-flash-lite-latest"),
        temperature=temperature,
        google_api_key=active_api_key(),
    )


def _content_to_text(content) -> str:
    """Normalize a LangChain message .content into plain text.

    Some Gemini responses return a list of content blocks (e.g. thinking
    models) instead of a plain string.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "\n".join(parts)
    return str(content)


# ---------------------------------------------------------------------------
# Node 1: load user profile (Stage 2 memory)
# ---------------------------------------------------------------------------

def load_profile_node(state: AgentState) -> AgentState:
    user_id = state.get("user_id") or DEFAULT_USER_ID
    profile = get_or_create_profile(user_id)
    point_value = state.get("point_value_inr") or profile.get("point_valuation") or 1.0
    return {**state, "user_id": user_id, "profile": profile, "point_value_inr": point_value}


# ---------------------------------------------------------------------------
# Node 2: intent classification + extraction
# ---------------------------------------------------------------------------

class CategorySpendModel(BaseModel):
    category: str = Field(description=f"One of: {', '.join(SPEND_CATEGORIES)}")
    amount: float


class IntentExtraction(BaseModel):
    intent: str = Field(description=f"One of: {', '.join(INTENT_CATEGORIES)}")
    spend_amount: float | None = None
    spend_category: str | None = None
    category_spends: list[CategorySpendModel] = Field(default_factory=list)
    transfer_points: float | None = None
    transfer_goal: str | None = Field(default=None, description="hotel | flights | cashback | luxury_travel | null")
    redemption_partner: str | None = Field(
        default=None,
        description="If the user names a specific loyalty/transfer partner they want their earned points "
        "to end up with (e.g. 'Marriott points', 'KrisFlyer miles', 'transfer to Bonvoy') — even within an "
        "otherwise single_transaction/card_comparison message — extract just the partner's name "
        "(e.g. 'Marriott', 'KrisFlyer'). Null if no specific partner was named.",
    )
    confidence: str = "medium"


def classify_intent_node(state: AgentState) -> AgentState:
    def _call():
        structured_llm = get_chat_model().with_structured_output(IntentExtraction)
        return structured_llm.invoke(
            [
                ("system", INTENT_EXTRACTION_INSTRUCTIONS),
                ("user", state["query"]),
            ]
        )

    result: IntentExtraction = call_with_fallback(_call)

    intent = result.intent if result.intent in INTENT_CATEGORIES else "missing_information"
    spend_category = result.spend_category if result.spend_category in SPEND_CATEGORIES else None
    category_spends = [dict(category=c.category, amount=c.amount) for c in result.category_spends]
    # A category the model couldn't map to a specific known one (e.g. "travel",
    # which spans flights and hotels with different rates) comes through as
    # "unknown" — that must also trigger clarification, not a monthly
    # allocation where nothing is eligible for an unresolvable category.
    has_unknown_category = any(c["category"] == "unknown" for c in category_spends)
    # Amount is not required to short-circuit to "missing_information": if the
    # category is known but universally excluded/unsupported (e.g. rent, fuel),
    # the agent can say so without needing an exact spend figure (spec Test Case 4).
    missing = (
        intent == "missing_information"
        or (intent in ("single_transaction", "card_comparison") and spend_category is None)
        or (intent == "monthly_optimization" and has_unknown_category)
    )

    return {
        **state,
        "intent": intent,
        "intent_confidence": result.confidence,
        "spend_amount": result.spend_amount,
        "spend_category": spend_category,
        "missing_information": missing,
        "category_spends": category_spends,
        "transfer_points": result.transfer_points,
        "transfer_goal": result.transfer_goal,
        "redemption_partner": result.redemption_partner,
    }


def route_by_intent(state: AgentState) -> str:
    if state.get("missing_information"):
        return "clarify_missing_info"
    intent = state.get("intent")
    if intent in ("single_transaction", "card_comparison"):
        return "calculate_single"
    if intent == "monthly_optimization":
        return "calculate_monthly"
    if intent == "transfer_strategy":
        return "clarify_transfer_goal"
    return "generate_answer"


# ---------------------------------------------------------------------------
# Clarification Node (spec Section 9, LangGraph node 3: "Asks follow-up
# questions if required.") — a real interrupt()-based exchange: pauses for the
# user's answer, folds it into the query, and loops back to re-classify intent
# rather than just returning a canned "please clarify" refusal.
# ---------------------------------------------------------------------------

MAX_CLARIFICATION_ATTEMPTS = 1


def _missing_info_question(state: AgentState) -> str:
    # Ask only for what's actually missing — an umbrella category like
    # "travel" already carries a valid amount, so re-asking for the amount
    # too is confusing and reads like the answer was ignored.
    category_spends = state.get("category_spends") or []
    has_unknown_category = any(c["category"] == "unknown" for c in category_spends)
    has_amount = state.get("spend_amount") is not None or any(
        c.get("amount") is not None for c in category_spends
    )

    if has_amount and (has_unknown_category or state.get("spend_category") is None):
        return (
            "Got the amount — which specific category is this for? "
            "(e.g. flights, hotels, dining, groceries, utilities, rent, insurance, fuel)"
        )
    return (
        "Could you tell me the spend amount and category? "
        "(e.g. flights, hotels, dining, groceries, utilities, rent, insurance, fuel)"
    )


def clarify_missing_info_node(state: AgentState) -> AgentState:
    attempts = state.get("clarification_attempts", 0)
    if attempts >= MAX_CLARIFICATION_ATTEMPTS:
        # Already asked once and still couldn't extract enough — give up
        # gracefully instead of looping forever.
        return {**state, "clarification_exhausted": True}

    answer = interrupt(
        {
            "kind": "missing_info",
            "question": _missing_info_question(state),
        }
    )
    return {
        **state,
        "query": f"{state['query']} {answer}",
        "clarification_attempts": attempts + 1,
        "missing_information": False,
        "clarification_exhausted": False,
    }


def route_after_clarify(state: AgentState) -> str:
    if state.get("clarification_exhausted"):
        return "generate_answer"
    return "classify_intent"


# ---------------------------------------------------------------------------
# Single transaction / card comparison
# ---------------------------------------------------------------------------

def _card_calc_summary(entry, amount, point_value) -> CardCalcSummary:
    validation = validate_rule(entry.card_name, entry.rule)
    if not validation.is_valid:
        return CardCalcSummary(
            card_name=entry.card_name, excluded=True, reward_type="unknown",
            reward_unit=validation.reason, raw_points_or_percent=0,
            cap_applied=False, cap_value=None, reward_value_inr=0.0, effective_return_pct=0.0,
            milestone_condition=None, effective_date=entry.effective_date,
            citations=[f"{c.card_name} p.{c.page_number}: {c.chunk_text[:160]}" for c in entry.chunks],
        )
    calc = calculate_reward(amount, entry.rule, point_value_inr=point_value)
    return CardCalcSummary(
        card_name=entry.card_name, excluded=calc.excluded, reward_type=calc.reward_type,
        reward_unit=calc.reward_unit, raw_points_or_percent=calc.raw_points_or_percent,
        cap_applied=calc.cap_applied, cap_value=calc.cap_value, reward_value_inr=calc.reward_value_inr,
        effective_return_pct=calc.effective_return_pct, milestone_condition=calc.milestone_condition,
        effective_date=entry.effective_date,
        citations=[f"{c.card_name} p.{c.page_number}: {c.chunk_text[:160]}" for c in entry.chunks],
    )


def _card_rule_summary_no_amount(entry) -> CardCalcSummary:
    """Category-level summary (exclusion/rate structure) when no spend amount
    was given — no monetary figures are computed or claimed."""
    citations = [f"{c.card_name} p.{c.page_number}: {c.chunk_text[:160]}" for c in entry.chunks]
    validation = validate_rule(entry.card_name, entry.rule)
    if not validation.is_valid:
        return CardCalcSummary(
            card_name=entry.card_name, excluded=True, reward_type="unknown",
            reward_unit=validation.reason, raw_points_or_percent=0,
            cap_applied=False, cap_value=None, reward_value_inr=0.0, effective_return_pct=0.0,
            milestone_condition=None, effective_date=entry.effective_date, citations=citations,
        )
    rule = entry.rule
    return CardCalcSummary(
        card_name=entry.card_name, excluded=rule.exclusion_flag, reward_type=rule.reward_type,
        reward_unit=rule.reward_unit, raw_points_or_percent=rule.reward_rate,
        cap_applied=False, cap_value=rule.monthly_cap, reward_value_inr=0.0, effective_return_pct=0.0,
        milestone_condition=rule.milestone_condition, effective_date=entry.effective_date, citations=citations,
    )


def _collect_evidence(card_data) -> list[dict]:
    """Flattens retrieved chunks (with real similarity distances) across cards
    into the structured form the Monitor UI shows — spec Section 9's
    Retrieval step, made genuinely inspectable rather than just cited inline."""
    evidence = []
    for entry in card_data:
        for c in entry.chunks:
            evidence.append(
                {
                    "card_name": c.card_name,
                    "page_number": c.page_number,
                    "distance": round(c.distance, 4),
                    "text": c.chunk_text[:220],
                }
            )
    evidence.sort(key=lambda e: e["distance"])
    return evidence


def calculate_single_node(state: AgentState) -> AgentState:
    """Pure calculation — no cross-card comparison here (that's compare_cards_node)."""
    category = state["spend_category"]
    amount = state.get("spend_amount")
    point_value = state.get("point_value_inr", 1.0)

    card_data = gather_category_data(spend_category=category, query_text=state["query"])

    if amount is None:
        results = [_card_rule_summary_no_amount(entry) for entry in card_data]
    else:
        results = [_card_calc_summary(entry, amount, point_value) for entry in card_data]

    redemption_partner = state.get("redemption_partner")
    redemption_partner_matches = (
        _find_redemption_partner_matches(redemption_partner, [entry.card_name for entry in card_data])
        if redemption_partner
        else []
    )

    return {
        **state,
        "card_results": results,
        "retrieved_evidence": _collect_evidence(card_data),
        "redemption_partner_matches": redemption_partner_matches,
    }


def _find_redemption_partner_matches(redemption_partner: str, card_names: list[str]) -> list[dict]:
    """For each retrieved card, checks its actual transfer partners for one
    matching the user's stated redemption preference (e.g. "Marriott") —
    so a card that can't reach that partner isn't silently recommended just
    because it earns the highest raw point value."""
    needle = redemption_partner.strip().lower()
    matches = []
    for card_name in card_names:
        card_matches = [
            {
                "card_name": card_name,
                "partner_name": p.partner_name,
                "partner_type": p.partner_type,
                "transfer_ratio": p.transfer_ratio,
            }
            for p in get_transfer_partners(card_name)
            if needle in p.partner_name.lower()
        ]
        if card_matches:
            matches.extend(card_matches)
        else:
            matches.append({"card_name": card_name, "partner_name": None, "partner_type": None, "transfer_ratio": None})
    return matches


# ---------------------------------------------------------------------------
# Monthly spend optimization (Use Case 2)
# ---------------------------------------------------------------------------

def _calculate_category(spend: dict, query: str, point_value: float) -> tuple[CategoryResult, list[dict]]:
    category, amount = spend["category"], spend["amount"]
    card_data = gather_category_data(spend_category=category, query_text=query)
    results = [_card_calc_summary(entry, amount, point_value) for entry in card_data]
    category_result = CategoryResult(category=category, amount=amount, card_results=results, recommended_card=None)
    return category_result, _collect_evidence(card_data)


def calculate_monthly_node(state: AgentState) -> AgentState:
    """Pure per-category calculation — no cross-card comparison here (that's compare_cards_node)."""
    point_value = state.get("point_value_inr", 1.0)
    spends = state.get("category_spends", [])
    query = state["query"]

    if len(spends) <= 1:
        pairs = [_calculate_category(spend, query, point_value) for spend in spends]
    else:
        # Categories are independent — each does its own retrieval + DB work,
        # so run them concurrently instead of serializing one category after another.
        with ThreadPoolExecutor(max_workers=min(len(spends), 8)) as executor:
            pairs = list(executor.map(lambda spend: _calculate_category(spend, query, point_value), spends))

    category_results = [pair[0] for pair in pairs]
    all_evidence = [e for pair in pairs for e in pair[1]]
    all_evidence.sort(key=lambda e: e["distance"])
    return {**state, "category_results": category_results, "retrieved_evidence": all_evidence}


# ---------------------------------------------------------------------------
# Transfer strategy (Use Case 3) — human-in-the-loop
# ---------------------------------------------------------------------------

def clarify_transfer_goal_node(state: AgentState) -> AgentState:
    if state.get("transfer_goal"):
        return state
    answer = interrupt(
        {
            "kind": "transfer_goal",
            "question": "Do you want to optimize this transfer for hotel stays, flights, cashback, or luxury travel?",
        }
    )
    return {**state, "transfer_goal": answer}


def confirm_transfer_node(state: AgentState) -> AgentState:
    if state.get("transfer_confirmed"):
        return state
    answer = interrupt(
        {
            "kind": "transfer_confirm",
            "question": (
                "Point transfers are usually irreversible. Confirm that you want me to calculate a "
                "transfer route using the currently retrieved partner ratios? (yes/no)"
            ),
        }
    )
    confirmed = str(answer).strip().lower() in ("yes", "y", "confirm", "confirmed", "ok", "okay")
    return {**state, "transfer_confirmed": confirmed}


def calculate_transfer_node(state: AgentState) -> AgentState:
    points = state.get("transfer_points") or 0
    goal = state.get("transfer_goal")
    cards_owned = (state.get("profile") or {}).get("cards_owned") or []
    cards_to_check = cards_owned if cards_owned else None  # None -> check all known cards

    goal_to_partner_type = {"hotel": "hotel", "luxury_travel": "hotel", "flights": "airline"}
    preferred_type = goal_to_partner_type.get(goal)

    options: list[TransferOption] = []
    from rag.retrieval import list_known_card_names

    for card_name in cards_to_check or list_known_card_names():
        for partner in get_transfer_partners(card_name):
            if preferred_type and partner.partner_type != preferred_type:
                continue
            calc = calculate_transfer(points, partner)
            note = calc.limit_note or ("within transfer limits" if calc.within_limits else "")
            options.append(
                TransferOption(
                    partner_name=f"{card_name} -> {calc.partner_name}",
                    partner_type=calc.partner_type,
                    transfer_ratio=calc.transfer_ratio,
                    estimated_value_inr=calc.partner_points_out,
                    notes=note,
                )
            )

    return {**state, "transfer_options": options}


# ---------------------------------------------------------------------------
# Comparison Node (spec Section 9, LangGraph node 7: "Compares all eligible
# cards.") — a genuine standalone step: ranks eligible cards, picks the best,
# runs after calculation and before the final answer is written.
# ---------------------------------------------------------------------------

def compare_cards_node(state: AgentState) -> AgentState:
    intent = state.get("intent")

    if intent in ("single_transaction", "card_comparison"):
        results = state.get("card_results", [])
        ranked = sorted((r for r in results if not r["excluded"]), key=lambda r: r["reward_value_inr"], reverse=True)

        redemption_matches = state.get("redemption_partner_matches")
        if redemption_matches:
            # A card that earns the most raw value but can't actually reach the
            # user's stated redemption partner shouldn't outrank one that can.
            can_reach = {m["card_name"] for m in redemption_matches if m["partner_name"]}
            if can_reach:
                ranked = sorted(ranked, key=lambda r: r["card_name"] not in can_reach)

        return {
            **state,
            "recommended_card": ranked[0]["card_name"] if ranked else None,
            "ranked_cards": [r["card_name"] for r in ranked],
        }

    if intent == "monthly_optimization":
        updated_category_results = []
        for cr in state.get("category_results", []):
            ranked = sorted(
                (r for r in cr["card_results"] if not r["excluded"]),
                key=lambda r: r["reward_value_inr"], reverse=True,
            )
            updated_category_results.append(
                CategoryResult(
                    category=cr["category"], amount=cr["amount"], card_results=cr["card_results"],
                    recommended_card=ranked[0]["card_name"] if ranked else None,
                )
            )
        return {**state, "category_results": updated_category_results}

    if intent == "transfer_strategy":
        options = state.get("transfer_options", [])
        ranked_options = sorted(options, key=lambda o: o.get("estimated_value_inr") or 0, reverse=True)
        return {**state, "transfer_options": ranked_options}

    return state


# ---------------------------------------------------------------------------
# Answer generation (shared across intents)
# ---------------------------------------------------------------------------

def _format_card_results(results: list[CardCalcSummary]) -> str:
    lines = []
    for r in results:
        if r["excluded"]:
            lines.append(f"- {r['card_name']}: EXCLUDED / no reward rule for this category.")
            continue
        lines.append(
            f"- {r['card_name']}: {r['reward_type']} = {r['raw_points_or_percent']} "
            f"({r['reward_unit']}), cap_applied={r['cap_applied']} (cap={r['cap_value']}), "
            f"reward_value_inr={r['reward_value_inr']}, effective_return={r['effective_return_pct']}%, "
            f"milestone={r['milestone_condition']}, document_effective_date={r.get('effective_date')}"
        )
        for c in r["citations"]:
            lines.append(f"    citation: {c}")
    return "\n".join(lines)


def _format_redemption_matches(redemption_partner: str | None, matches: list[dict]) -> str:
    if not redemption_partner:
        return ""
    lines = [
        f"\nUser also stated a redemption preference: they want their points to end up as "
        f"'{redemption_partner}'. Retrieved transfer-partner data per card (already retrieved, "
        f"do not invent a partner or ratio not listed here):"
    ]
    for m in matches:
        if m["partner_name"]:
            lines.append(
                f"- {m['card_name']}: CAN reach '{redemption_partner}' via partner "
                f"'{m['partner_name']}' ({m['partner_type']}), ratio {m['transfer_ratio']}."
            )
        else:
            lines.append(f"- {m['card_name']}: CANNOT reach '{redemption_partner}' — no matching transfer partner retrieved.")
    lines.append(
        "Do not recommend a card that cannot reach the user's stated redemption partner just because it "
        "earns the highest raw point value — prefer a card that both earns well AND can reach that partner, "
        "and explicitly say so. If no retrieved card can reach it, say so plainly instead of recommending one "
        "anyway. Invite the user to confirm if they'd like an exact transfer-value calculation for their "
        "points once earned (this requires a separate confirmation step before any transfer is calculated)."
    )
    return "\n".join(lines) + "\n"


def _extract_token_usage(response) -> int | None:
    usage = getattr(response, "usage_metadata", None)
    if usage and usage.get("total_tokens"):
        return usage["total_tokens"]
    return None


def generate_answer_node(state: AgentState) -> AgentState:
    if state.get("missing_information"):
        answer = (
            "I do not have enough information to make a grounded recommendation. "
            "Could you clarify the exact spend amount and category (e.g. flights, hotels, "
            "dining, groceries, utilities, rent, insurance, fuel)?"
        )
        return {**state, "final_answer": answer}

    intent = state.get("intent")

    if intent in ("single_transaction", "card_comparison"):
        if not state.get("card_results") or all(r["excluded"] for r in state["card_results"]):
            answer = (
                f"I do not have enough information to recommend a card for the "
                f"'{state['spend_category']}' category — no reward rule was found in the "
                f"retrieved card documents for any known card."
            )
            return {**state, "final_answer": answer}

        context = _format_card_results(state["card_results"])
        redemption_block = _format_redemption_matches(
            state.get("redemption_partner"), state.get("redemption_partner_matches") or []
        )

        if state.get("spend_amount") is None:
            # Category known (and not universally excluded) but no amount given —
            # describe eligibility/rates qualitatively, no invented monetary figures.
            user_prompt = (
                f"User query: {state['query']}\n"
                f"Parsed spend category: {state['spend_category']} (no spend amount was given)\n\n"
                f"Retrieved rate/eligibility data per card (already retrieved, do not invent numbers "
                f"beyond what's shown; the reward_value_inr/effective_return fields here are placeholders "
                f"and must NOT be reported since no amount was given):\n{context}\n"
                f"{redemption_block}\n"
                f"{NO_AMOUNT_INSTRUCTIONS}"
            )
        else:
            user_prompt = (
                f"User query: {state['query']}\n"
                f"Parsed spend amount: Rs.{state['spend_amount']}\n"
                f"Parsed spend category: {state['spend_category']}\n"
                f"Assumed point value: Rs.{state.get('point_value_inr', 1.0)} per point\n\n"
                f"Calculation results per card (already computed, do not recompute):\n{context}\n"
                f"{redemption_block}\n"
                f"{RECOMMENDATION_INSTRUCTIONS}"
            )
        response = call_with_fallback(
            lambda: get_chat_model(temperature=0.2).invoke([("system", SYSTEM_PROMPT), ("user", user_prompt)])
        )
        return {**state, "final_answer": _content_to_text(response.content), "token_usage": _extract_token_usage(response)}

    if intent == "monthly_optimization":
        blocks = []
        for cr in state.get("category_results", []):
            blocks.append(f"Category: {cr['category']} (Rs.{cr['amount']})")
            blocks.append(_format_card_results(cr["card_results"]))
        context = "\n".join(blocks)
        user_prompt = (
            f"User query: {state['query']}\n"
            f"Assumed point value: Rs.{state.get('point_value_inr', 1.0)} per point\n\n"
            f"Per-category calculation results (already computed, do not recompute):\n{context}\n\n"
            f"{MONTHLY_OPTIMIZATION_INSTRUCTIONS}"
        )
        response = call_with_fallback(
            lambda: get_chat_model(temperature=0.2).invoke([("system", SYSTEM_PROMPT), ("user", user_prompt)])
        )
        return {**state, "final_answer": _content_to_text(response.content), "token_usage": _extract_token_usage(response)}

    if intent == "transfer_strategy":
        if not state.get("transfer_confirmed"):
            answer = "Transfer calculation cancelled — no confirmation received. No point transfer route was computed."
            return {**state, "final_answer": answer}

        options = state.get("transfer_options", [])
        if not options:
            answer = (
                "I do not have enough information to suggest a transfer route — no matching "
                "transfer partners were found for the stated goal among the retrieved card data."
            )
            return {**state, "final_answer": answer}

        lines = [
            f"- {o['partner_name']} ({o['partner_type']}, ratio {o['transfer_ratio']}): "
            f"~{o['estimated_value_inr']} partner points. {o['notes']}"
            for o in options
        ]
        context = "\n".join(lines)
        user_prompt = (
            f"User query: {state['query']}\n"
            f"Reward points to transfer: {state.get('transfer_points')}\n"
            f"Stated redemption goal: {state.get('transfer_goal')}\n\n"
            f"Retrieved transfer options (already computed, do not recompute):\n{context}\n\n"
            f"{TRANSFER_STRATEGY_INSTRUCTIONS}"
        )
        response = call_with_fallback(
            lambda: get_chat_model(temperature=0.2).invoke([("system", SYSTEM_PROMPT), ("user", user_prompt)])
        )
        return {**state, "final_answer": _content_to_text(response.content), "token_usage": _extract_token_usage(response)}

    return {**state, "final_answer": "I could not determine what you're asking for. Could you rephrase?"}


# ---------------------------------------------------------------------------
# Guardrail node (Stage 3) — checks the generated answer, does not block it
# ---------------------------------------------------------------------------

def _evidence_text_for_qualitative_check(
    card_results: list[dict], transfer_options: list[dict], redemption_matches: list[dict] | None = None
) -> str:
    parts = []
    for r in card_results:
        cap_note = f"cap_value={r['cap_value']}" if r.get("cap_value") is not None else "no cap"
        parts.append(
            f"{r['card_name']}: {r.get('reward_unit', '')} milestone={r.get('milestone_condition')} "
            f"excluded={r.get('excluded')} {cap_note}"
        )
        parts.extend(r.get("citations") or [])
    for o in transfer_options:
        parts.append(f"{o['partner_name']} ({o['partner_type']}, ratio {o['transfer_ratio']}): {o['notes']}")
    for m in redemption_matches or []:
        if m["partner_name"]:
            parts.append(f"{m['card_name']} transfer partner match: {m['partner_name']} ({m['partner_type']}, ratio {m['transfer_ratio']})")
        else:
            parts.append(f"{m['card_name']}: no transfer partner match found for stated redemption preference")
    return "\n".join(parts)


def guardrail_node(state: AgentState) -> AgentState:
    if state.get("missing_information") or not state.get("final_answer"):
        return {**state, "guardrail_passed": True, "guardrail_notices": []}

    intent = state.get("intent")
    card_results: list[dict] = []
    transfer_options: list[dict] = []

    if intent == "transfer_strategy":
        if not state.get("transfer_confirmed"):
            # Cancelled/declined transfer — nothing to ground-check.
            return {**state, "guardrail_passed": True, "guardrail_notices": []}
        transfer_options = state.get("transfer_options", [])
        report = check_transfer_answer(answer=state["final_answer"], transfer_options=transfer_options)
    else:
        additional_amounts = []
        if intent in ("single_transaction", "card_comparison"):
            card_results = state.get("card_results", [])
        elif intent == "monthly_optimization":
            card_results = [r for cr in state.get("category_results", []) for r in cr["card_results"]]
            additional_amounts = [cr["amount"] for cr in state.get("category_results", [])]

        report = check_answer(
            answer=state["final_answer"],
            card_results=card_results,
            spend_amount=state.get("spend_amount"),
            additional_grounded_amounts=additional_amounts,
        )

    # Second-pass LLM-judge check for qualitative (non-numeric) hallucinations,
    # e.g. an invented benefit/feature that carries no Rs. figure and so would
    # slip past the numeric-traceability check above. Skipped for an honest
    # "insufficient information" refusal — there's no recommendation being
    # made to fact-check, and the judge would otherwise misread the refusal
    # sentence itself as an ungrounded claim.
    answer_lower = state["final_answer"].lower()
    is_refusal = "not enough information" in answer_lower or "do not have enough" in answer_lower
    if is_refusal:
        qualitative_report = GuardrailReport(passed=True, checks={"qualitative_grounding": True}, notices=[])
    else:
        evidence_text = _evidence_text_for_qualitative_check(
            card_results, transfer_options, state.get("redemption_partner_matches")
        )
        qualitative_report = call_with_fallback(
            lambda: check_qualitative_claims(state["final_answer"], evidence_text, get_chat_model())
        )

    all_notices = report.notices + qualitative_report.notices
    all_passed = report.passed and qualitative_report.passed

    final_answer = state["final_answer"]
    if not all_passed:
        notice_lines = "\n".join(f"- {n}" for n in all_notices)
        final_answer = f"{final_answer}\n\n---\n⚠️ **Guardrail notice** (automated check, review before acting):\n{notice_lines}"

    return {
        **state,
        "final_answer": final_answer,
        "guardrail_passed": all_passed,
        "guardrail_notices": all_notices,
    }


# ---------------------------------------------------------------------------
# Save learned preferences back to user_profiles (Stage 2 memory)
# ---------------------------------------------------------------------------

def _summarize_turn(state: AgentState) -> str:
    intent = state.get("intent", "unknown")
    if intent in ("single_transaction", "card_comparison"):
        return (
            f"Asked about {state.get('spend_category')} spend "
            f"(Rs.{state.get('spend_amount')}); recommended {state.get('recommended_card')}."
        )
    if intent == "monthly_optimization":
        categories = ", ".join(c["category"] for c in state.get("category_spends", []))
        return f"Asked for monthly card allocation across: {categories}."
    if intent == "transfer_strategy":
        return (
            f"Asked about transferring {state.get('transfer_points')} points "
            f"(goal: {state.get('transfer_goal')}); confirmed={state.get('transfer_confirmed')}."
        )
    return f"Query: {state.get('query', '')[:100]}"


def save_profile_node(state: AgentState) -> AgentState:
    user_id = state.get("user_id") or DEFAULT_USER_ID
    updates = {}
    if state.get("category_spends"):
        updates["monthly_spend_pattern"] = {c["category"]: c["amount"] for c in state["category_spends"]}
    if state.get("transfer_goal"):
        updates["preferred_reward_type"] = state["transfer_goal"]
    if state.get("final_answer") and not state.get("missing_information"):
        updates["conversation_summary"] = _summarize_turn(state)
    if updates:
        update_profile(user_id, **updates)
    return state
