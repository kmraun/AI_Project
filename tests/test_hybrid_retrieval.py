# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Tests for hybrid (keyword + vector) retrieval (spec Section 7: "Hybrid
retrieval if possible: keyword + vector search"). The RRF fusion math is
tested with fake in-memory rows (no DB/LLM needed); the end-to-end behavior
against the real corpus is tested separately.
"""

from types import SimpleNamespace

from rag.retrieval import _fuse_rrf, retrieve_relevant_chunks


def _chunk(chunk_id, card_name="Test Card", text="text"):
    return SimpleNamespace(chunk_id=chunk_id, card_name=card_name, chunk_text=text, page_number=1)


def test_fuse_rrf_rewards_appearing_in_both_lists():
    a, b, c = _chunk(1), _chunk(2), _chunk(3)
    # 'a' ranks #1 in vector but is absent from keyword results.
    vector_rows = [(a, 0.1), (b, 0.2), (c, 0.3)]
    # 'b' ranks #1 in keyword and #2 in vector — should win overall via RRF.
    keyword_rows = [(b, 0.9), (c, 0.5)]

    fused = _fuse_rrf(vector_rows, keyword_rows, top_k=3)
    fused_ids = [f.chunk_id for f in fused]
    assert fused_ids[0] == 2  # 'b' appears in both lists near the top -> wins


def test_fuse_rrf_respects_top_k():
    rows = [(_chunk(i), 0.1 * i) for i in range(1, 6)]
    fused = _fuse_rrf(rows, [], top_k=2)
    assert len(fused) == 2


def test_fuse_rrf_keyword_only_hit_gets_included():
    a = _chunk(1)
    fused = _fuse_rrf(vector_rows=[], keyword_rows=[(a, 0.9)], top_k=5)
    assert len(fused) == 1
    assert fused[0].chunk_id == 1


def test_retrieve_relevant_chunks_hybrid_vs_vector_only_flag():
    """Both modes should run without error and return results for a known query."""
    hybrid_results = retrieve_relevant_chunks("annual fee waiver", card_names=None, top_k=5, use_hybrid=True)
    vector_only_results = retrieve_relevant_chunks("annual fee waiver", card_names=None, top_k=5, use_hybrid=False)
    assert len(hybrid_results) > 0
    assert len(vector_only_results) > 0
