# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Integration test for the source_chunk_id backfill (spec Section 12 Tables 3/4
column naming). Requires the sample cards to already be ingested + seeded.
"""

from database.backfill_source_chunks import backfill
from database.db import get_session
from database.models import RewardRule, TransferPartner


def test_backfill_populates_most_reward_rules():
    backfill()
    session = get_session()
    try:
        total = session.query(RewardRule).count()
        matched = session.query(RewardRule).filter(RewardRule.source_chunk_id.isnot(None)).count()
        assert total > 0
        assert matched / total >= 0.9  # best-effort keyword match, not required to be perfect
    finally:
        session.close()


def test_backfill_populates_all_transfer_partners():
    backfill()
    session = get_session()
    try:
        total = session.query(TransferPartner).count()
        matched = session.query(TransferPartner).filter(TransferPartner.source_chunk_id.isnot(None)).count()
        assert total > 0
        assert matched == total
    finally:
        session.close()


def test_backfilled_chunk_belongs_to_the_same_card():
    session = get_session()
    try:
        from database.models import DocumentChunk

        rules_with_chunk = (
            session.query(RewardRule).filter(RewardRule.source_chunk_id.isnot(None)).limit(10).all()
        )
        assert rules_with_chunk
        for rule in rules_with_chunk:
            chunk = session.query(DocumentChunk).filter_by(chunk_id=rule.source_chunk_id).first()
            assert chunk.card_name == rule.card_name
    finally:
        session.close()
