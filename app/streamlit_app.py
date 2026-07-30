import os

import requests
import streamlit as st

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000/api")

st.set_page_config(page_title="Credit Card Rewards Optimization Agent", page_icon="💳", layout="centered")

st.title("💳 Intelligent Credit Card & Rewards Optimization Agent")
st.caption(
    "Stage 3 — Streamlit UI talking to a FastAPI backend that runs the LangGraph agent "
    "(memory, tool use, human-in-the-loop confirmation, guardrail checks, monitoring). "
    "Answers are grounded in retrieved card documents and computed by calculator tools, "
    "not guessed by the LLM."
)


def api_get(path: str, **params):
    r = requests.get(f"{API_BASE_URL}{path}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def api_post(path: str, json: dict):
    r = requests.post(f"{API_BASE_URL}{path}", json=json, timeout=60)
    r.raise_for_status()
    return r.json()


with st.sidebar:
    st.header("Settings")
    point_value = st.number_input("Assumed point value (INR per point)", min_value=0.1, value=1.0, step=0.1)
    user_id = st.text_input("User ID (for memory/preferences)", value="demo_user")
    st.divider()
    st.subheader("Cards in this demo")
    try:
        for card in api_get("/cards")["cards"]:
            st.write(f"- {card}")
    except Exception as e:
        st.warning(f"Could not reach API at {API_BASE_URL}: {e}")
    st.divider()
    try:
        health = api_get("/health")
        st.caption(f"🟢 API connected — {health.get('tracing')}")
    except Exception:
        st.caption(f"🔴 API not reachable at {API_BASE_URL}. Start it with: uvicorn backend.main:app --port 8000")
    st.divider()
    st.caption(
        "⚠️ Card terms used here are synthetic sample documents for development "
        "and testing — not real issuer terms. Do not use for real financial decisions."
    )
    st.divider()
    if st.button("Start new conversation"):
        st.session_state.thread_id = None
        st.session_state.pending_question = None
        st.session_state.history = []
        st.rerun()

if "history" not in st.session_state:
    st.session_state.history = []  # list of {"role", "text", "log_id"?}
if "thread_id" not in st.session_state:
    st.session_state.thread_id = None
if "pending_question" not in st.session_state:
    st.session_state.pending_question = None

chat_tab, monitoring_tab = st.tabs(["💬 Chat", "📊 Monitoring Dashboard"])

with chat_tab:
    for i, msg in enumerate(st.session_state.history):
        with st.chat_message(msg["role"]):
            st.markdown(msg["text"])
            if msg["role"] == "assistant" and msg.get("log_id"):
                col1, col2 = st.columns([1, 10])
                with col1:
                    if st.button("👍", key=f"up_{i}"):
                        api_post("/feedback", {"query_id": msg["log_id"], "feedback": "thumbs_up"})
                        st.toast("Thanks for the feedback!")
                with col2:
                    if st.button("👎", key=f"down_{i}"):
                        api_post("/feedback", {"query_id": msg["log_id"], "feedback": "thumbs_down"})
                        st.toast("Thanks — we'll use this to improve.")

    placeholder = (
        st.session_state.pending_question
        if st.session_state.pending_question
        else "e.g. I am spending Rs.50,000 on flights. Which card should I use?"
    )
    user_input = st.chat_input(placeholder)

    if user_input:
        st.session_state.history.append({"role": "user", "text": user_input})

        with st.spinner("Thinking..."):
            try:
                if st.session_state.pending_question and st.session_state.thread_id:
                    result = api_post(
                        "/resume", {"thread_id": st.session_state.thread_id, "answer": user_input}
                    )
                else:
                    result = api_post(
                        "/query",
                        {
                            "query": user_input,
                            "point_value_inr": point_value,
                            "user_id": user_id,
                        },
                    )
                    st.session_state.thread_id = result["thread_id"]

                if result.get("awaiting_clarification"):
                    question = result.get("clarification_question", "Could you clarify?")
                    st.session_state.pending_question = question
                    st.session_state.history.append({"role": "assistant", "text": question})
                else:
                    st.session_state.pending_question = None
                    answer_text = result.get("final_answer", "(no answer generated)")
                    st.session_state.history.append(
                        {"role": "assistant", "text": answer_text, "log_id": result.get("log_id")}
                    )
                    st.session_state.last_result = result
            except Exception as e:
                st.session_state.history.append({"role": "assistant", "text": f"Something went wrong: {e}"})

        st.rerun()

    if st.session_state.get("last_result") and not st.session_state.pending_question:
        with st.expander("Show raw calculation / retrieval data for the last answer"):
            r = st.session_state.last_result
            st.json(
                {
                    "intent": r.get("intent"),
                    "guardrail_passed": r.get("guardrail_passed"),
                    "guardrail_notices": r.get("guardrail_notices"),
                    "latency_ms": r.get("latency_ms"),
                    "token_usage": r.get("token_usage"),
                    "card_results": r.get("card_results"),
                    "category_results": r.get("category_results"),
                    "transfer_options": r.get("transfer_options"),
                }
            )

with monitoring_tab:
    st.subheader("Recent recommendations")
    st.caption("Query, retrieved evidence, recommended card, confidence, latency, token usage, and user feedback.")
    if st.button("Refresh"):
        st.rerun()
    try:
        logs = api_get("/monitoring/logs", limit=30)["logs"]
        if logs:
            st.dataframe(logs, use_container_width=True)
            avg_latency = sum(l["latency_ms"] or 0 for l in logs) / len(logs)
            thumbs_up = sum(1 for l in logs if l["user_feedback"] == "thumbs_up")
            thumbs_down = sum(1 for l in logs if l["user_feedback"] == "thumbs_down")
            col1, col2, col3 = st.columns(3)
            col1.metric("Avg latency (ms)", f"{avg_latency:.0f}")
            col2.metric("👍 Feedback", thumbs_up)
            col3.metric("👎 Feedback", thumbs_down)
        else:
            st.info("No recommendations logged yet — ask a question in the Chat tab first.")
    except Exception as e:
        st.warning(f"Could not load monitoring data: {e}")
