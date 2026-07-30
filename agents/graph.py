# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
import time
import uuid

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command

from agents.nodes import (
    calculate_monthly_node,
    calculate_single_node,
    calculate_transfer_node,
    classify_intent_node,
    clarify_missing_info_node,
    clarify_transfer_goal_node,
    compare_cards_node,
    confirm_transfer_node,
    generate_answer_node,
    guardrail_node,
    load_profile_node,
    route_after_clarify,
    route_by_intent,
    save_profile_node,
)
from agents.state import AgentState
from monitoring.custom_logger import log_recommendation


# Display labels for the Monitor UI's trace panel — our graph combines
# retrieval + rule validation + calculation into one node per intent (see
# VERIFICATION.md), so the label reflects that honestly rather than claiming
# separate steps we don't have.
NODE_DISPLAY_LABELS = {
    "load_profile": "Load user memory",
    "classify_intent": "Intent classification",
    "clarify_missing_info": "Clarification",
    "calculate_single": "Retrieval, validation & calculation",
    "calculate_monthly": "Retrieval, validation & calculation",
    "clarify_transfer_goal": "Clarify transfer goal",
    "confirm_transfer": "Human approval",
    "calculate_transfer": "Transfer calculation",
    "compare_cards": "Comparison",
    "generate_answer": "Final answer generation",
    "guardrail_check": "Guardrail check",
    "save_profile": "Save memory",
}


def _timed(name: str, fn):
    """Wraps a node function to record its real wall-clock latency into
    state['node_timings'] — used by the Monitor view's trace panel. A node
    that pauses on interrupt() propagates that exception before returning,
    so only completed nodes get a timing entry."""

    def wrapped(state: AgentState) -> AgentState:
        start = time.time()
        result = fn(state)
        elapsed_ms = (time.time() - start) * 1000
        existing = state.get("node_timings") or []
        entry = {"node": name, "label": NODE_DISPLAY_LABELS.get(name, name), "ms": round(elapsed_ms, 1)}
        return {**result, "node_timings": existing + [entry]}

    return wrapped


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("load_profile", _timed("load_profile", load_profile_node))
    graph.add_node("classify_intent", _timed("classify_intent", classify_intent_node))
    graph.add_node("clarify_missing_info", _timed("clarify_missing_info", clarify_missing_info_node))
    graph.add_node("calculate_single", _timed("calculate_single", calculate_single_node))
    graph.add_node("calculate_monthly", _timed("calculate_monthly", calculate_monthly_node))
    graph.add_node("clarify_transfer_goal", _timed("clarify_transfer_goal", clarify_transfer_goal_node))
    graph.add_node("confirm_transfer", _timed("confirm_transfer", confirm_transfer_node))
    graph.add_node("calculate_transfer", _timed("calculate_transfer", calculate_transfer_node))
    graph.add_node("compare_cards", _timed("compare_cards", compare_cards_node))
    graph.add_node("generate_answer", _timed("generate_answer", generate_answer_node))
    graph.add_node("guardrail_check", _timed("guardrail_check", guardrail_node))
    graph.add_node("save_profile", _timed("save_profile", save_profile_node))

    graph.set_entry_point("load_profile")
    graph.add_edge("load_profile", "classify_intent")

    graph.add_conditional_edges(
        "classify_intent",
        route_by_intent,
        {
            "calculate_single": "calculate_single",
            "calculate_monthly": "calculate_monthly",
            "clarify_transfer_goal": "clarify_transfer_goal",
            "clarify_missing_info": "clarify_missing_info",
            "generate_answer": "generate_answer",
        },
    )

    graph.add_conditional_edges(
        "clarify_missing_info",
        route_after_clarify,
        {"classify_intent": "classify_intent", "generate_answer": "generate_answer"},
    )

    graph.add_edge("calculate_single", "compare_cards")
    graph.add_edge("calculate_monthly", "compare_cards")

    graph.add_edge("clarify_transfer_goal", "confirm_transfer")
    graph.add_edge("confirm_transfer", "calculate_transfer")
    graph.add_edge("calculate_transfer", "compare_cards")

    graph.add_edge("compare_cards", "generate_answer")

    graph.add_edge("generate_answer", "guardrail_check")
    graph.add_edge("guardrail_check", "save_profile")
    graph.add_edge("save_profile", END)

    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer)


_compiled_graph = None


def get_agent():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def new_thread_id() -> str:
    return str(uuid.uuid4())


def _maybe_log(result: dict, latency_ms: float) -> None:
    """Log to recommendation_logs only once the graph has actually produced a
    final answer (i.e. it isn't paused on an interrupt waiting for the user).
    Stores the resulting log row id on result['_log_id'] so the UI can attach
    feedback (thumbs up/down) to this specific run."""
    if result.get("__interrupt__"):
        return
    if not result.get("final_answer"):
        return
    try:
        result["_log_id"] = log_recommendation(result, latency_ms)
    except Exception:
        # Monitoring must never break the user-facing recommendation flow.
        pass


def run_query(
    query: str,
    point_value_inr: float = 1.0,
    user_id: str | None = None,
    thread_id: str | None = None,
) -> dict:
    """Runs a fresh query. Returns the resulting state, which will contain
    `__interrupt__` if the graph paused for a clarification/confirmation
    question — in that case call resume_query() with the same thread_id."""
    agent = get_agent()
    thread_id = thread_id or new_thread_id()
    config = {"configurable": {"thread_id": thread_id}}
    initial_state: AgentState = {
        "query": query,
        "user_id": user_id,
        "point_value_inr": point_value_inr,
    }
    start = time.time()
    result = agent.invoke(initial_state, config=config)
    latency_ms = (time.time() - start) * 1000
    result["_thread_id"] = thread_id
    result["latency_ms"] = latency_ms
    result["latest_trace"] = result.get("node_timings") or []
    _maybe_log(result, latency_ms)
    return result


def resume_query(answer: str, thread_id: str) -> dict:
    """Resumes a graph run that paused at an interrupt() with the user's answer."""
    agent = get_agent()
    config = {"configurable": {"thread_id": thread_id}}
    prior_timing_count = len(agent.get_state(config).values.get("node_timings") or [])
    start = time.time()
    result = agent.invoke(Command(resume=answer), config=config)
    latency_ms = (time.time() - start) * 1000
    result["_thread_id"] = thread_id
    result["latency_ms"] = latency_ms
    result["latest_trace"] = (result.get("node_timings") or [])[prior_timing_count:]
    _maybe_log(result, latency_ms)
    return result


if __name__ == "__main__":
    result = run_query("I am spending Rs.50,000 on flights. Which card should I use?")
    print(result["final_answer"])
