# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Writes each agent run to the recommendation_logs table for monitoring
(spec Section 12 / Stage 3 "Monitoring": query, retrieved chunks, recommended
card, estimated value, confidence, latency, token usage).
"""

import json
import re

from database.db import get_session
from database.models import RecommendationLog


_CONFIDENCE_VALUE_RE = re.compile(r"^[\s*_-]*([A-Za-z][A-Za-z\- ]*?)[\s*.]*$")


def _extract_confidence_label(final_answer: str) -> str | None:
    """Find the first line containing 'confidence' and take the text after
    its last colon (handles both "Confidence: High" and
    "**Confidence Level:** Medium-High" style headings)."""
    for line in final_answer.splitlines():
        if "confidence" not in line.lower():
            continue
        if ":" not in line:
            continue
        value_part = line.rsplit(":", 1)[1]
        match = _CONFIDENCE_VALUE_RE.match(value_part)
        if match and match.group(1).strip():
            return match.group(1).strip()
    return None


def _collect_citations(state: dict) -> list[str]:
    intent = state.get("intent")
    if intent in ("single_transaction", "card_comparison"):
        results = state.get("card_results", [])
    elif intent == "monthly_optimization":
        results = [r for cr in state.get("category_results", []) for r in cr["card_results"]]
    else:
        results = []
    citations = []
    for r in results:
        citations.extend(r.get("citations", []))
    return citations


def _estimated_value(state: dict) -> float | None:
    intent = state.get("intent")
    recommended = state.get("recommended_card")
    if intent in ("single_transaction", "card_comparison") and recommended:
        for r in state.get("card_results", []):
            if r["card_name"] == recommended:
                return r["reward_value_inr"]
    return None


def log_recommendation(state: dict, latency_ms: float) -> int:
    session = get_session()
    try:
        trace = {
            "node_timings": state.get("latest_trace") or state.get("node_timings") or [],
            "retrieved_evidence": state.get("retrieved_evidence") or [],
        }
        entry = RecommendationLog(
            user_id=state.get("user_id"),
            query_text=state.get("query", ""),
            retrieved_chunks=json.dumps(_collect_citations(state)),
            recommended_card=state.get("recommended_card"),
            estimated_value=_estimated_value(state),
            confidence_score=_extract_confidence_label(state.get("final_answer", "")),
            latency_ms=latency_ms,
            token_usage=state.get("token_usage"),
            intent=state.get("intent"),
            trace_json=json.dumps(trace),
        )
        session.add(entry)
        session.commit()
        return entry.query_id
    finally:
        session.close()


def get_recent_logs(limit: int = 20) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(RecommendationLog)
            .order_by(RecommendationLog.created_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "query_id": r.query_id,
                "user_id": r.user_id,
                "query_text": r.query_text,
                "recommended_card": r.recommended_card,
                "estimated_value": r.estimated_value,
                "confidence_score": r.confidence_score,
                "latency_ms": r.latency_ms,
                "token_usage": r.token_usage,
                "user_feedback": r.user_feedback,
                "intent": r.intent,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    finally:
        session.close()


def get_trace(query_id: int) -> dict | None:
    """Returns the real per-node timing + retrieval evidence trace for a
    specific logged query, for the Monitor UI's trace panel."""
    session = get_session()
    try:
        entry = session.query(RecommendationLog).filter_by(query_id=query_id).first()
        if not entry:
            return None
        trace = json.loads(entry.trace_json) if entry.trace_json else {"node_timings": [], "retrieved_evidence": []}
        return {
            "query_id": entry.query_id,
            "query_text": entry.query_text,
            "intent": entry.intent,
            "recommended_card": entry.recommended_card,
            "confidence_score": entry.confidence_score,
            "latency_ms": entry.latency_ms,
            "token_usage": entry.token_usage,
            "node_timings": trace.get("node_timings", []),
            "retrieved_evidence": trace.get("retrieved_evidence", []),
        }
    finally:
        session.close()


def set_feedback(query_id: int, feedback: str) -> None:
    session = get_session()
    try:
        entry = session.query(RecommendationLog).filter_by(query_id=query_id).first()
        if entry:
            entry.user_feedback = feedback
            session.commit()
    finally:
        session.close()
