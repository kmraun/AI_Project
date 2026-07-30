# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Integration tests for retrieval. Requires a running PostgreSQL/pgvector
instance with the sample cards already ingested (see README setup steps) and
a valid GOOGLE_API_KEY for embeddings.
"""

from rag.retrieval import list_known_card_names, retrieve_relevant_chunks
from tools.retriever import gather_category_data, get_reward_rule


def test_known_cards_present():
    cards = list_known_card_names()
    assert "Axis Bank Atlas" in cards
    assert "SBI Cashback" in cards
    # >= rather than == : the Ingest page supports uploading additional cards
    # at runtime, so the catalog may legitimately grow beyond the 5 seeded here.
    assert len(cards) >= 5


def test_retrieval_returns_chunks_for_known_card():
    chunks = retrieve_relevant_chunks("flight booking rewards", card_names=["Axis Bank Atlas"], top_k=2)
    assert len(chunks) > 0
    assert all(c.card_name == "Axis Bank Atlas" for c in chunks)


def test_get_reward_rule_for_flights_axis_atlas():
    rule = get_reward_rule("Axis Bank Atlas", "flights")
    assert rule is not None
    assert rule.reward_rate == 5
    assert rule.exclusion_flag is False


def test_get_reward_rule_missing_category_returns_none():
    rule = get_reward_rule("Axis Bank Atlas", "not_a_real_category")
    assert rule is None


def test_gather_category_data_flags_exclusions():
    data = gather_category_data("insurance", "insurance premium payment")
    by_card = {d.card_name: d for d in data}
    assert by_card["Axis Bank Atlas"].rule.exclusion_flag is True
    assert by_card["HDFC Infinia"].rule.exclusion_flag is False
