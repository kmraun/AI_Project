# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Extracts structured reward_rules and transfer_partners rows directly from the
ingested document_chunks — documents are the single source of truth for these
numbers, not hand-authored Python data. An LLM reads each card's full set of
retrieved chunks and returns structured rules via Gemini's structured-output
mode, citing the exact chunk it read each rule from (source_chunk_id).

Must run AFTER rag.ingest_pdfs, since it needs document_chunks to exist for
each card.

Run: python -m database.extract_reward_rules
"""

import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError
from pydantic import BaseModel, Field

from agents.gemini_keys import active_api_key, switch_to_fallback
from agents.prompts import SPEND_CATEGORIES
from database.db import get_session
from database.models import CardDocument, DocumentChunk, RewardRule, TransferPartner

load_dotenv()

EXTRACTABLE_CATEGORIES = [c for c in SPEND_CATEGORIES if c != "unknown"]


class ExtractedRewardRule(BaseModel):
    spend_category: str = Field(description=f"Exactly one of: {', '.join(EXTRACTABLE_CATEGORIES)}")
    reward_type: str = Field(description="Exactly one of: points, cashback")
    reward_rate: float = Field(
        description="Points earned per reward_base rupees spent (reward_type=points), "
        "or the cashback percentage (reward_type=cashback). Use 0 if exclusion_flag is true."
    )
    reward_base: float = Field(default=100, description="Rupees per unit for points, e.g. 100 or 150. Unused for cashback.")
    reward_unit: str = Field(description="Human-readable unit exactly as it would appear in an answer, e.g. 'EDGE Miles per Rs.100' or '% cashback (online booking)'")
    monthly_cap: float | None = Field(default=None, description="Monthly cap on points earned (points) or cashback value in INR (cashback), if the document states one")
    annual_cap: float | None = None
    exclusion_flag: bool = Field(description="True if this category explicitly earns NO reward on this card per the document")
    milestone_condition: str | None = Field(default=None, description="Any milestone/bonus spend threshold mentioned for this card, else null")
    source_chunk_index: int = Field(description="The [N] index (from the numbered chunk list you were given) of the chunk that states this rule")
    confidence: float = Field(ge=0, le=1, description="1.0 if the document explicitly states this rate for this exact category; lower (e.g. 0.5-0.7) if inferred from a base/default rate rather than an explicit category line")


class ExtractedTransferPartner(BaseModel):
    partner_name: str
    partner_type: str = Field(description="Exactly one of: airline, hotel")
    transfer_ratio: str = Field(description="e.g. '5:4' meaning 5 card points = 4 partner points")
    minimum_transfer_points: float | None = None
    maximum_transfer_points: float | None = None
    source_chunk_index: int = Field(description="The [N] index of the chunk that states this partner's transfer terms")


class CardExtraction(BaseModel):
    reward_rules: list[ExtractedRewardRule]
    transfer_partners: list[ExtractedTransferPartner]


EXTRACTION_INSTRUCTIONS = f"""You are extracting structured, machine-readable
reward rules from a credit card's reward program terms document. You will be
given the card's document chunks, each prefixed with a [N] index and its page
number.

For EVERY spend category in this list, emit exactly one reward_rules entry:
{", ".join(EXTRACTABLE_CATEGORIES)}
(Skip "offline_general" unless the document explicitly distinguishes an
offline vs. online rate — most cards don't.)

Rules:
- Only use numbers/facts explicitly present in the provided chunks. Never
  invent a rate, cap, or partner that is not stated.
- If a category is not mentioned as accelerated, but the document states a
  base/default rate that applies to "most retail categories" or similar,
  use that base rate for the category and set confidence to 0.6-0.8 (inferred,
  not explicit).
- If a category is explicitly excluded from earning, set exclusion_flag=true
  and reward_rate=0.
- source_chunk_index must be the index of the chunk that most directly
  supports the rule (the accelerated-rate line, the exclusion line, or the
  base-rate line you relied on).
- Extract every transfer partner mentioned, with its transfer ratio, min/max
  transfer points, and the chunk it came from. If the card has no transfer
  partner section (e.g. a pure cashback card), return an empty list.
"""


def get_extraction_model() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=os.environ.get("CHAT_MODEL", "gemini-flash-lite-latest"),
        temperature=0.0,
        google_api_key=active_api_key(),
    )


def _numbered_chunk_text(chunks: list[DocumentChunk]) -> str:
    return "\n\n".join(f"[{i}] (p.{c.page_number}) {c.chunk_text}" for i, c in enumerate(chunks))


def extract_for_card(card_name: str, chunks: list[DocumentChunk], max_retries: int = 5) -> CardExtraction:
    messages = [
        ("system", EXTRACTION_INSTRUCTIONS),
        ("user", f"Card: {card_name}\n\n{_numbered_chunk_text(chunks)}"),
    ]
    for attempt in range(max_retries):
        try:
            llm = get_extraction_model().with_structured_output(CardExtraction)
            return llm.invoke(messages)
        except ChatGoogleGenerativeAIError as e:
            msg = str(e)
            if "RESOURCE_EXHAUSTED" not in msg and "429" not in msg:
                raise
            if "PerDay" in msg:
                if switch_to_fallback():
                    continue
                raise RuntimeError(
                    f"Gemini daily free-tier quota (500 requests/day) is exhausted while extracting "
                    f"{card_name}. This is not a transient rate limit — retrying now will not help. "
                    f"Re-run `python -m database.extract_reward_rules` after the quota resets, or with a "
                    f"different/paid API key."
                ) from e
            if attempt < max_retries - 1:
                wait_s = 25 * (attempt + 1)
                print(f"  Rate limited extracting {card_name}, retrying in {wait_s}s (attempt {attempt + 1}/{max_retries})...")
                time.sleep(wait_s)
                continue
            raise


def extract_all(force: bool = False) -> tuple[int, int]:
    """Extracts reward_rules/transfer_partners per card, committing after each
    card so a rate-limit failure partway through only needs to redo the
    remaining cards (cards already extracted this run are skipped on rerun
    unless force=True)."""
    session = get_session()
    try:
        card_docs = session.query(CardDocument).order_by(CardDocument.card_name).all()

        total_rules = 0
        total_partners = 0
        for doc in card_docs:
            if not force and session.query(RewardRule).filter_by(card_name=doc.card_name).count() > 0:
                print(f"Skipping {doc.card_name}: already has extracted reward_rules (pass force=True to redo).")
                continue

            chunks = (
                session.query(DocumentChunk)
                .filter_by(document_id=doc.document_id)
                .order_by(DocumentChunk.chunk_id)
                .all()
            )
            if not chunks:
                print(f"Skipping {doc.card_name}: no ingested chunks found — run `python -m rag.ingest_pdfs` first.")
                continue

            result = extract_for_card(doc.card_name, chunks)

            session.query(RewardRule).filter_by(card_name=doc.card_name).delete()
            session.query(TransferPartner).filter_by(card_name=doc.card_name).delete()

            for r in result.reward_rules:
                chunk_id = chunks[r.source_chunk_index].chunk_id if 0 <= r.source_chunk_index < len(chunks) else None
                session.add(
                    RewardRule(
                        card_name=doc.card_name,
                        spend_category=r.spend_category,
                        reward_type=r.reward_type,
                        reward_rate=r.reward_rate,
                        reward_base=r.reward_base or 100,
                        reward_unit=r.reward_unit,
                        monthly_cap=r.monthly_cap,
                        annual_cap=r.annual_cap,
                        exclusion_flag=r.exclusion_flag,
                        milestone_condition=r.milestone_condition,
                        source_document_id=doc.document_id,
                        source_chunk_id=chunk_id,
                        confidence_score=r.confidence,
                    )
                )
                total_rules += 1

            for p in result.transfer_partners:
                chunk_id = chunks[p.source_chunk_index].chunk_id if 0 <= p.source_chunk_index < len(chunks) else None
                session.add(
                    TransferPartner(
                        card_name=doc.card_name,
                        partner_name=p.partner_name,
                        partner_type=p.partner_type,
                        transfer_ratio=p.transfer_ratio,
                        minimum_transfer_points=p.minimum_transfer_points,
                        maximum_transfer_points=p.maximum_transfer_points,
                        source_document_id=doc.document_id,
                        source_chunk_id=chunk_id,
                    )
                )
                total_partners += 1

            session.commit()
            print(
                f"Extracted {len(result.reward_rules)} reward rules and "
                f"{len(result.transfer_partners)} transfer partners for {doc.card_name}"
            )
        print(f"\nExtraction complete. Total: {total_rules} reward rules, {total_partners} transfer partners.")
        return total_rules, total_partners
    finally:
        session.close()


if __name__ == "__main__":
    extract_all()
