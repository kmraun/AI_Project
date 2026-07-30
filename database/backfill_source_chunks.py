# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Fallback repair tool for reward_rules.source_chunk_id / transfer_partners.source_chunk_id
(spec Section 12 Tables 3/4 name this column "source_chunk_id" — chunk-level
attribution). database.extract_reward_rules already assigns source_chunk_id
directly from the chunk the LLM cited during extraction, so this is normally
a no-op; it exists to best-effort backfill any row that extraction left
unlinked, by keyword matching against the already-ingested document_chunks.

Run: python -m database.backfill_source_chunks
"""

from database.db import get_session
from database.models import DocumentChunk, RewardRule, TransferPartner

CATEGORY_KEYWORDS = {
    "flights": "flight",
    "hotels": "hotel",
    "dining": "dining",
    "groceries": "grocer",
    "utilities": "utilit",
    "rent": "rent",
    "insurance": "insurance",
    "fuel": "fuel",
    "offline_general": "offline",
}


def _best_matching_chunk_id(session, card_name: str, keyword: str) -> int | None:
    chunk = (
        session.query(DocumentChunk)
        .filter(DocumentChunk.card_name == card_name, DocumentChunk.chunk_text.ilike(f"%{keyword}%"))
        .order_by(DocumentChunk.chunk_id)
        .first()
    )
    return chunk.chunk_id if chunk else None


def backfill() -> tuple[int, int]:
    session = get_session()
    rules_updated = 0
    partners_updated = 0
    try:
        for rule in session.query(RewardRule).filter(RewardRule.source_chunk_id.is_(None)).all():
            keyword = CATEGORY_KEYWORDS.get(rule.spend_category, rule.spend_category)
            chunk_id = _best_matching_chunk_id(session, rule.card_name, keyword)
            if chunk_id:
                rule.source_chunk_id = chunk_id
                rules_updated += 1

        for partner in session.query(TransferPartner).filter(TransferPartner.source_chunk_id.is_(None)).all():
            # Match on the first word of the partner name (e.g. "Marriott" from "Marriott Bonvoy").
            keyword = partner.partner_name.split()[0]
            chunk_id = _best_matching_chunk_id(session, partner.card_name, keyword)
            if chunk_id:
                partner.source_chunk_id = chunk_id
                partners_updated += 1

        session.commit()
        print(f"Backfilled source_chunk_id for {rules_updated} reward_rules and {partners_updated} transfer_partners.")
        return rules_updated, partners_updated
    finally:
        session.close()


if __name__ == "__main__":
    backfill()
