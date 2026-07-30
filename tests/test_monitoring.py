# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from monitoring.custom_logger import _extract_confidence_label, get_recent_logs, log_recommendation, set_feedback

SAMPLE_STATE = {
    "user_id": "pytest_user",
    "query": "pytest logging query",
    "intent": "single_transaction",
    "recommended_card": "Axis Bank Atlas",
    "spend_amount": 50000,
    "card_results": [
        {
            "card_name": "Axis Bank Atlas", "excluded": False, "reward_value_inr": 2500.0,
            "citations": ["Axis Bank Atlas p.1: sample citation"],
        },
    ],
    "final_answer": "Recommended card: Axis Bank Atlas\nConfidence: High\nPlease verify with issuer.",
    "token_usage": 321,
}


def test_log_recommendation_round_trip():
    query_id = log_recommendation(SAMPLE_STATE, latency_ms=999.0)
    assert query_id is not None

    logs = get_recent_logs(limit=50)
    matching = [l for l in logs if l["query_id"] == query_id]
    assert len(matching) == 1
    entry = matching[0]
    assert entry["recommended_card"] == "Axis Bank Atlas"
    assert entry["estimated_value"] == 2500.0
    assert entry["confidence_score"] == "High"
    assert entry["latency_ms"] == 999.0
    assert entry["token_usage"] == 321


def test_set_feedback_persists():
    query_id = log_recommendation(SAMPLE_STATE, latency_ms=500.0)
    set_feedback(query_id, "thumbs_up")
    logs = get_recent_logs(limit=50)
    entry = next(l for l in logs if l["query_id"] == query_id)
    assert entry["user_feedback"] == "thumbs_up"


def test_extract_confidence_handles_simple_format():
    assert _extract_confidence_label("Confidence: High\nReason: blah") == "High"


def test_extract_confidence_handles_markdown_heading_format():
    text = "### Confidence Level\n* **Confidence Level:** High\n* Reason: blah"
    assert _extract_confidence_label(text) == "High"


def test_extract_confidence_handles_hyphenated_value():
    assert _extract_confidence_label("**Confidence Level:** Medium-High") == "Medium-High"


def test_extract_confidence_returns_none_when_absent():
    assert _extract_confidence_label("no confidence mentioned here") is None
