# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from datetime import datetime, date

from pgvector.sqlalchemy import Vector
from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, Boolean
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

EMBEDDING_DIM = 1536  # text-embedding-3-small


class Base(DeclarativeBase):
    pass


class CardDocument(Base):
    """Metadata about an uploaded card T&C / reward program document."""

    __tablename__ = "card_documents"

    document_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_name: Mapped[str] = mapped_column(String(120), nullable=False)
    issuer: Mapped[str] = mapped_column(String(80), nullable=False)
    document_type: Mapped[str] = mapped_column(String(80), default="reward_terms")
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DocumentChunk(Base):
    """A chunk of card document text with its embedding, used for RAG retrieval."""

    __tablename__ = "document_chunks"

    chunk_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("card_documents.document_id"), nullable=False)
    card_name: Mapped[str] = mapped_column(String(120), nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM), nullable=False)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class RewardRule(Base):
    """Structured, cleanly extracted reward rule for a card + spend category."""

    __tablename__ = "reward_rules"

    rule_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_name: Mapped[str] = mapped_column(String(120), nullable=False)
    spend_category: Mapped[str] = mapped_column(String(80), nullable=False)
    reward_type: Mapped[str] = mapped_column(String(40), nullable=False)  # points | cashback
    reward_rate: Mapped[float] = mapped_column(Float, nullable=False)
    reward_base: Mapped[float] = mapped_column(Float, default=100)
    # for reward_type="points": reward_rate points earned per reward_base rupees spent.
    # for reward_type="cashback": reward_rate is a percentage, reward_base is unused.
    reward_unit: Mapped[str] = mapped_column(String(80), nullable=False)  # e.g. "points per Rs.100", "% cashback"
    monthly_cap: Mapped[float | None] = mapped_column(Float, nullable=True)
    annual_cap: Mapped[float | None] = mapped_column(Float, nullable=True)
    exclusion_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    milestone_condition: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_document_id: Mapped[int | None] = mapped_column(ForeignKey("card_documents.document_id"), nullable=True)
    # spec Section 12 Table 3 names this column "source_chunk_id" (chunk-level
    # attribution); kept alongside source_document_id (document-level, used at
    # seed time before chunks exist) rather than replacing it. Backfilled by
    # database/backfill_source_chunks.py once ingestion has run.
    source_chunk_id: Mapped[int | None] = mapped_column(ForeignKey("document_chunks.chunk_id"), nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0)


class TransferPartner(Base):
    """Point transfer partner rules for a card."""

    __tablename__ = "transfer_partners"

    partner_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_name: Mapped[str] = mapped_column(String(120), nullable=False)
    partner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    partner_type: Mapped[str] = mapped_column(String(40), nullable=False)  # airline | hotel
    transfer_ratio: Mapped[str] = mapped_column(String(40), nullable=False)  # e.g. "5:4"
    minimum_transfer_points: Mapped[float | None] = mapped_column(Float, nullable=True)
    maximum_transfer_points: Mapped[float | None] = mapped_column(Float, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_document_id: Mapped[int | None] = mapped_column(ForeignKey("card_documents.document_id"), nullable=True)
    # spec Section 12 Table 4 names this column "source_chunk_id" — see the
    # same note on RewardRule above.
    source_chunk_id: Mapped[int | None] = mapped_column(ForeignKey("document_chunks.chunk_id"), nullable=True)


class UserProfile(Base):
    """Stores user preferences (used starting Stage 2 for memory/personalization)."""

    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    cards_owned: Mapped[str | None] = mapped_column(Text, nullable=True)  # comma-separated card names
    preferred_reward_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    point_valuation: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_spend_pattern: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON string
    preferred_partners: Mapped[str | None] = mapped_column(Text, nullable=True)
    conversation_summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class RecommendationLog(Base):
    """Stores agent outputs for monitoring/evaluation."""

    __tablename__ = "recommendation_logs"

    query_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    retrieved_chunks: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON string of chunk ids
    recommended_card: Mapped[str | None] = mapped_column(String(120), nullable=True)
    estimated_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[str | None] = mapped_column(String(40), nullable=True)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    token_usage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_feedback: Mapped[str | None] = mapped_column(String(20), nullable=True)  # thumbs_up | thumbs_down
    intent: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # JSON: {"node_timings": [...], "retrieved_evidence": [...]} — real per-node
    # trace + retrieval scores for the Monitor UI's trace panel.
    trace_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
