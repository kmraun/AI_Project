# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
import re
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func

from agents.graph import new_thread_id, resume_query, run_query
from database.db import get_session
from database.extract_reward_rules import extract_for_card
from database.models import CardDocument, DocumentChunk, RewardRule, TransferPartner
from monitoring.custom_logger import get_recent_logs, get_trace, set_feedback
from monitoring.langsmith_config import langsmith_status
from rag.ingest_pdfs import ingest_document
from rag.retrieval import list_known_card_names

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "data" / "uploaded_pdfs"


class QueryRequest(BaseModel):
    query: str
    point_value_inr: float = 1.0
    user_id: str | None = None
    thread_id: str | None = None


class ResumeRequest(BaseModel):
    thread_id: str
    answer: str


class FeedbackRequest(BaseModel):
    query_id: int
    feedback: str  # thumbs_up | thumbs_down


class AgentResponse(BaseModel):
    thread_id: str
    awaiting_clarification: bool
    clarification_question: str | None = None
    clarification_kind: str | None = None
    final_answer: str | None = None
    intent: str | None = None
    spend_amount: float | None = None
    spend_category: str | None = None
    point_value_inr: float | None = None
    recommended_card: str | None = None
    card_results: list | None = None
    category_results: list | None = None
    transfer_options: list | None = None
    guardrail_passed: bool | None = None
    guardrail_notices: list | None = None
    latency_ms: float | None = None
    token_usage: int | None = None
    log_id: int | None = None


def _to_response(result: dict) -> AgentResponse:
    interrupts = result.get("__interrupt__")
    if interrupts:
        return AgentResponse(
            thread_id=result["_thread_id"],
            awaiting_clarification=True,
            clarification_question=interrupts[0].value.get("question"),
            clarification_kind=interrupts[0].value.get("kind"),
            intent=result.get("intent"),
            transfer_options=result.get("transfer_options"),
        )
    return AgentResponse(
        thread_id=result["_thread_id"],
        awaiting_clarification=False,
        final_answer=result.get("final_answer"),
        intent=result.get("intent"),
        spend_amount=result.get("spend_amount"),
        spend_category=result.get("spend_category"),
        point_value_inr=result.get("point_value_inr"),
        recommended_card=result.get("recommended_card"),
        card_results=result.get("card_results"),
        category_results=result.get("category_results"),
        transfer_options=result.get("transfer_options"),
        guardrail_passed=result.get("guardrail_passed"),
        guardrail_notices=result.get("guardrail_notices"),
        latency_ms=result.get("latency_ms"),
        token_usage=result.get("token_usage"),
        log_id=result.get("_log_id"),
    )


@router.get("/health")
def health():
    return {"status": "ok", "tracing": langsmith_status()}


@router.get("/cards")
def get_cards():
    return {"cards": list_known_card_names()}


@router.post("/query", response_model=AgentResponse)
def post_query(req: QueryRequest):
    thread_id = req.thread_id or new_thread_id()
    try:
        result = run_query(
            req.query, point_value_inr=req.point_value_inr, user_id=req.user_id, thread_id=thread_id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return _to_response(result)


@router.post("/resume", response_model=AgentResponse)
def post_resume(req: ResumeRequest):
    try:
        result = resume_query(req.answer, req.thread_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return _to_response(result)


@router.post("/feedback")
def post_feedback(req: FeedbackRequest):
    set_feedback(req.query_id, req.feedback)
    return {"status": "ok"}


@router.get("/monitoring/logs")
def monitoring_logs(limit: int = 30):
    return {"logs": get_recent_logs(limit=limit)}


@router.get("/monitoring/logs/{query_id}/trace")
def monitoring_log_trace(query_id: int):
    trace = get_trace(query_id)
    if not trace:
        raise HTTPException(status_code=404, detail="query_id not found")
    return trace


@router.get("/ingest/documents")
def ingest_documents():
    session = get_session()
    try:
        chunk_counts = dict(
            session.query(DocumentChunk.document_id, func.count(DocumentChunk.chunk_id))
            .group_by(DocumentChunk.document_id)
            .all()
        )
        max_pages = dict(
            session.query(DocumentChunk.document_id, func.max(DocumentChunk.page_number))
            .group_by(DocumentChunk.document_id)
            .all()
        )
        docs = session.query(CardDocument).order_by(CardDocument.card_name).all()
        documents = [
            {
                "document_id": d.document_id,
                "card_name": d.card_name,
                "issuer": d.issuer,
                "document_type": d.document_type,
                "effective_date": d.effective_date.isoformat() if d.effective_date else None,
                "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else None,
                "pages": max_pages.get(d.document_id) or 0,
                "chunks": chunk_counts.get(d.document_id, 0),
                "status": "Indexed" if chunk_counts.get(d.document_id, 0) > 0 else "Pending",
            }
            for d in docs
        ]
        pipeline = {
            "pdfs": len(documents),
            "pages": sum(doc["pages"] for doc in documents),
            "chunks": sum(doc["chunks"] for doc in documents),
            "embedded": sum(doc["chunks"] for doc in documents),
        }
        return {"pipeline": pipeline, "documents": documents}
    finally:
        session.close()


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "card"


@router.post("/ingest/upload")
def ingest_upload(
    file: UploadFile = File(...),
    card_name: str = Form(...),
    issuer: str = Form(...),
    document_type: str = Form("reward_terms"),
):
    # Deliberately a sync `def`, not `async def`: this handler calls fully
    # synchronous, blocking work (DB queries, PDF parsing, embedding calls,
    # and the reward-rule extraction LLM call with its own retry/backoff
    # sleeps). FastAPI runs sync handlers in a worker thread; an async def
    # here would block the single asyncio event loop for the whole
    # duration, hanging every other request on the server (including
    # /health) until this one finished.
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    session = get_session()
    try:
        existing = session.query(CardDocument).filter_by(card_name=card_name).first()
        if existing and session.query(DocumentChunk).filter_by(document_id=existing.document_id).count() > 0:
            raise HTTPException(
                status_code=409,
                detail=f"'{card_name}' is already ingested. Remove it first if you want to replace it.",
            )

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        pdf_path = UPLOAD_DIR / f"{_slugify(card_name)}.pdf"
        pdf_path.write_bytes(file.file.read())

        card_doc, chunk_count = ingest_document(session, pdf_path, card_name, issuer, document_type)
        session.commit()

        if chunk_count == 0:
            raise HTTPException(status_code=422, detail="No extractable text was found in this PDF.")

        extraction_error = None
        try:
            chunks = (
                session.query(DocumentChunk)
                .filter_by(document_id=card_doc.document_id)
                .order_by(DocumentChunk.chunk_id)
                .all()
            )
            result = extract_for_card(card_doc.card_name, chunks)
            for r in result.reward_rules:
                chunk_id = chunks[r.source_chunk_index].chunk_id if 0 <= r.source_chunk_index < len(chunks) else None
                session.add(
                    RewardRule(
                        card_name=card_doc.card_name, spend_category=r.spend_category, reward_type=r.reward_type,
                        reward_rate=r.reward_rate, reward_base=r.reward_base or 100, reward_unit=r.reward_unit,
                        monthly_cap=r.monthly_cap, annual_cap=r.annual_cap, exclusion_flag=r.exclusion_flag,
                        milestone_condition=r.milestone_condition, source_document_id=card_doc.document_id,
                        source_chunk_id=chunk_id, confidence_score=r.confidence,
                    )
                )
            for p in result.transfer_partners:
                chunk_id = chunks[p.source_chunk_index].chunk_id if 0 <= p.source_chunk_index < len(chunks) else None
                session.add(
                    TransferPartner(
                        card_name=card_doc.card_name, partner_name=p.partner_name, partner_type=p.partner_type,
                        transfer_ratio=p.transfer_ratio, minimum_transfer_points=p.minimum_transfer_points,
                        maximum_transfer_points=p.maximum_transfer_points, source_document_id=card_doc.document_id,
                        source_chunk_id=chunk_id,
                    )
                )
            session.commit()
        except Exception as e:
            session.rollback()
            extraction_error = str(e)

        return {
            "document_id": card_doc.document_id,
            "card_name": card_doc.card_name,
            "chunks": chunk_count,
            "reward_rules_extracted": extraction_error is None,
            "extraction_error": extraction_error,
        }
    finally:
        session.close()


@router.delete("/ingest/documents/{document_id}")
def ingest_delete_document(document_id: int):
    session = get_session()
    try:
        doc = session.query(CardDocument).filter_by(document_id=document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="document_id not found")

        # reward_rules/transfer_partners.source_chunk_id references
        # document_chunks.chunk_id, so those rows must go first.
        session.query(RewardRule).filter_by(source_document_id=document_id).delete()
        session.query(TransferPartner).filter_by(source_document_id=document_id).delete()
        session.query(DocumentChunk).filter_by(document_id=document_id).delete()
        session.delete(doc)
        session.commit()
        return {"status": "ok", "removed_card": doc.card_name}
    finally:
        session.close()
