# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Retriever tool: fetches both structured reward rules (for calculation) and
unstructured RAG chunks (for citation/explanation) for a spend category across
one or more cards.
"""

from dataclasses import dataclass

from database.db import get_session
from database.models import CardDocument, RewardRule, TransferPartner
from rag.retrieval import RetrievedChunk, retrieve_relevant_chunks, list_known_card_names

ALL_CARDS = list_known_card_names


@dataclass
class CardCategoryData:
    card_name: str
    rule: RewardRule | None
    chunks: list[RetrievedChunk]
    effective_date: str | None = None


def get_effective_date(card_name: str) -> str | None:
    session = get_session()
    try:
        doc = session.query(CardDocument).filter_by(card_name=card_name).first()
        return doc.effective_date.isoformat() if doc and doc.effective_date else None
    finally:
        session.close()


def get_reward_rule(card_name: str, spend_category: str) -> RewardRule | None:
    session = get_session()
    try:
        return (
            session.query(RewardRule)
            .filter(RewardRule.card_name == card_name, RewardRule.spend_category == spend_category)
            .first()
        )
    finally:
        session.close()


def get_transfer_partners(card_name: str) -> list[TransferPartner]:
    session = get_session()
    try:
        return session.query(TransferPartner).filter(TransferPartner.card_name == card_name).all()
    finally:
        session.close()


def get_reward_rules_for_cards(cards: list[str], spend_category: str) -> dict[str, RewardRule]:
    """Batched replacement for calling get_reward_rule() once per card — a single
    query with an IN clause instead of N round trips."""
    session = get_session()
    try:
        rows = (
            session.query(RewardRule)
            .filter(RewardRule.card_name.in_(cards), RewardRule.spend_category == spend_category)
            .all()
        )
        return {row.card_name: row for row in rows}
    finally:
        session.close()


def get_effective_dates_for_cards(cards: list[str]) -> dict[str, str | None]:
    """Batched replacement for calling get_effective_date() once per card."""
    session = get_session()
    try:
        rows = session.query(CardDocument).filter(CardDocument.card_name.in_(cards)).all()
        return {
            doc.card_name: doc.effective_date.isoformat() if doc.effective_date else None
            for doc in rows
        }
    finally:
        session.close()


def gather_category_data(
    spend_category: str,
    query_text: str,
    card_names: list[str] | None = None,
    top_k_chunks: int = 3,
) -> list[CardCategoryData]:
    """For each card, fetch its structured reward rule (if any) for the category,
    plus the most relevant RAG chunks for the query (for grounded explanation)."""
    cards = card_names or list_known_card_names()
    chunks_by_card: dict[str, list[RetrievedChunk]] = {}
    for chunk in retrieve_relevant_chunks(query_text, card_names=cards, top_k=top_k_chunks):
        chunks_by_card.setdefault(chunk.card_name, []).append(chunk)

    rules_by_card = get_reward_rules_for_cards(cards, spend_category)
    dates_by_card = get_effective_dates_for_cards(cards)

    results = []
    for card in cards:
        results.append(
            CardCategoryData(
                card_name=card, rule=rules_by_card.get(card), chunks=chunks_by_card.get(card, []),
                effective_date=dates_by_card.get(card),
            )
        )
    return results
