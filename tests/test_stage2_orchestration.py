# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Stage 2 tests that exercise routing, tool logic, memory, and the
human-in-the-loop transfer flow WITHOUT calling the live LLM (so they don't
consume Gemini API quota) — only classify_intent_node / generate_answer_node
require a live model and are covered separately in test_agent_outputs.py.
"""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command

from agents.nodes import (
    calculate_monthly_node,
    calculate_transfer_node,
    clarify_missing_info_node,
    clarify_transfer_goal_node,
    compare_cards_node,
    confirm_transfer_node,
    route_after_clarify,
    route_by_intent,
)
from agents.state import AgentState
from database.user_profile import get_or_create_profile, update_profile


def test_route_by_intent_single_transaction():
    assert route_by_intent({"intent": "single_transaction", "missing_information": False}) == "calculate_single"


def test_route_by_intent_card_comparison():
    assert route_by_intent({"intent": "card_comparison", "missing_information": False}) == "calculate_single"


def test_route_by_intent_monthly():
    assert route_by_intent({"intent": "monthly_optimization", "missing_information": False}) == "calculate_monthly"


def test_route_by_intent_transfer():
    assert route_by_intent({"intent": "transfer_strategy", "missing_information": False}) == "clarify_transfer_goal"


def test_route_by_intent_missing_information_short_circuits():
    assert route_by_intent({"intent": "single_transaction", "missing_information": True}) == "clarify_missing_info"


def test_compare_cards_node_ranks_and_picks_best_single_transaction():
    state = {
        "intent": "single_transaction",
        "card_results": [
            {"card_name": "A", "excluded": False, "reward_value_inr": 100},
            {"card_name": "B", "excluded": False, "reward_value_inr": 500},
            {"card_name": "C", "excluded": True, "reward_value_inr": 0},
        ],
    }
    result = compare_cards_node(state)
    assert result["recommended_card"] == "B"
    assert result["ranked_cards"] == ["B", "A"]


def test_compare_cards_node_sorts_transfer_options():
    state = {
        "intent": "transfer_strategy",
        "transfer_options": [
            {"partner_name": "X", "estimated_value_inr": 100},
            {"partner_name": "Y", "estimated_value_inr": 900},
        ],
    }
    result = compare_cards_node(state)
    assert [o["partner_name"] for o in result["transfer_options"]] == ["Y", "X"]


def test_clarify_missing_info_node_asks_once_then_gives_up():
    from langgraph.checkpoint.memory import MemorySaver as _MemorySaver
    from langgraph.graph import StateGraph as _StateGraph, END as _END
    from langgraph.types import Command as _Command
    from agents.state import AgentState as _AgentState

    g = _StateGraph(_AgentState)
    g.add_node("clarify_missing_info", clarify_missing_info_node)
    g.set_entry_point("clarify_missing_info")
    g.add_conditional_edges(
        "clarify_missing_info", route_after_clarify, {"classify_intent": _END, "generate_answer": _END}
    )
    compiled = g.compile(checkpointer=_MemorySaver())

    config = {"configurable": {"thread_id": "clarify-node-test"}}
    r1 = compiled.invoke({"query": "which card?", "missing_information": True}, config=config)
    assert r1.get("__interrupt__") is not None

    r2 = compiled.invoke(_Command(resume="still vague"), config=config)
    assert r2["clarification_attempts"] == 1
    assert r2["clarification_exhausted"] is False
    assert r2["missing_information"] is False
    assert "still vague" in r2["query"]


def test_calculate_monthly_node_picks_best_card_per_category():
    """calculate_monthly_node only calculates; compare_cards_node (a separate
    graph node, mirroring spec's distinct Calculation vs Comparison nodes)
    is what actually ranks/picks the best card per category."""
    state = {
        "query": "monthly test",
        "intent": "monthly_optimization",
        "point_value_inr": 1.0,
        "category_spends": [
            {"category": "flights", "amount": 50000},
            {"category": "insurance", "amount": 25000},
        ],
    }
    calculated = calculate_monthly_node(state)
    assert all(cr["recommended_card"] is None for cr in calculated["category_results"])

    result = compare_cards_node(calculated)
    by_category = {cr["category"]: cr for cr in result["category_results"]}
    # Amex Platinum Travel's document-extracted flights rate (accelerated Amex
    # Travel portal booking) and IDFC WEALTH's extracted rate can legitimately
    # tie or beat Axis/SBI depending on the extraction run — see
    # test_agent_outputs.py for the same note.
    assert by_category["flights"]["recommended_card"] in ("Axis Bank Atlas", "SBI Cashback", "Amex Platinum Travel", "IDFC WEALTH")
    assert by_category["insurance"]["recommended_card"] in ("HDFC Infinia", "HDFC Diners Club Black")


def _build_transfer_subgraph():
    g = StateGraph(AgentState)
    g.add_node("clarify_transfer_goal", clarify_transfer_goal_node)
    g.add_node("confirm_transfer", confirm_transfer_node)
    g.add_node("calculate_transfer", calculate_transfer_node)
    g.set_entry_point("clarify_transfer_goal")
    g.add_edge("clarify_transfer_goal", "confirm_transfer")
    g.add_edge("confirm_transfer", "calculate_transfer")
    g.add_edge("calculate_transfer", END)
    return g.compile(checkpointer=MemorySaver())


def test_transfer_flow_interrupts_for_goal_then_confirmation():
    compiled = _build_transfer_subgraph()
    config = {"configurable": {"thread_id": "test-thread-1"}}
    state = {
        "query": "transfer test",
        "transfer_points": 40000,
        "profile": {"cards_owned": ["HDFC Diners Club Black"]},
    }

    r1 = compiled.invoke(state, config=config)
    assert r1.get("__interrupt__") is not None
    assert "hotel" in r1["__interrupt__"][0].value["question"].lower()

    r2 = compiled.invoke(Command(resume="hotel"), config=config)
    assert r2.get("__interrupt__") is not None
    assert "confirm" in r2["__interrupt__"][0].value["question"].lower()

    r3 = compiled.invoke(Command(resume="yes"), config=config)
    assert r3.get("__interrupt__") is None
    assert r3["transfer_confirmed"] is True
    assert len(r3["transfer_options"]) == 1  # only the hotel partner (Marriott Bonvoy)
    assert r3["transfer_options"][0]["partner_type"] == "hotel"


def test_transfer_flow_declines_confirmation():
    compiled = _build_transfer_subgraph()
    config = {"configurable": {"thread_id": "test-thread-2"}}
    state = {"query": "transfer test 2", "transfer_points": 10000, "profile": {}}

    compiled.invoke(state, config=config)
    compiled.invoke(Command(resume="flights"), config=config)
    r3 = compiled.invoke(Command(resume="no"), config=config)

    assert r3["transfer_confirmed"] is False


def test_user_profile_memory_round_trip():
    update_profile("stage2_test_user", preferred_reward_type="hotel", point_valuation=1.5)
    profile = get_or_create_profile("stage2_test_user")
    assert profile["preferred_reward_type"] == "hotel"
    assert profile["point_valuation"] == 1.5
