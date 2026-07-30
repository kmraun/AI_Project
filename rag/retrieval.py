# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from sqlalchemy import func

from database.db import get_session
from database.models import DocumentChunk
from rag.embed_documents import embed_query

# Reciprocal Rank Fusion constant (standard default; de-emphasizes rank
# differences among top results while still rewarding appearing in both lists).
RRF_K = 60
FTS_LANGUAGE = "english"


@dataclass
class RetrievedChunk:
    chunk_id: int
    card_name: str
    chunk_text: str
    page_number: int | None
    distance: float


def _vector_candidates(session, query_embedding, card_name: str | None, pool_size: int):
    distance_col = DocumentChunk.embedding.cosine_distance(query_embedding).label("distance")
    q = session.query(DocumentChunk, distance_col)
    if card_name:
        q = q.filter(DocumentChunk.card_name == card_name)
    return q.order_by(distance_col).limit(pool_size).all()


def _keyword_candidates(session, query_text: str, card_name: str | None, pool_size: int):
    """PostgreSQL full-text search (the 'keyword' half of hybrid retrieval,
    spec Section 7: 'Hybrid retrieval if possible: keyword + vector search').
    Computed on the fly with to_tsvector rather than a stored/generated
    column — fine at this corpus size; a materialized tsvector column with a
    GIN index would be the next step at larger scale."""
    tsvector = func.to_tsvector(FTS_LANGUAGE, DocumentChunk.chunk_text)
    tsquery = func.plainto_tsquery(FTS_LANGUAGE, query_text)
    rank_col = func.ts_rank(tsvector, tsquery).label("rank")
    q = session.query(DocumentChunk, rank_col).filter(tsvector.op("@@")(tsquery))
    if card_name:
        q = q.filter(DocumentChunk.card_name == card_name)
    return q.order_by(rank_col.desc()).limit(pool_size).all()


def _fuse_rrf(vector_rows, keyword_rows, top_k: int) -> list[RetrievedChunk]:
    """Reciprocal Rank Fusion: score(doc) = sum(1 / (RRF_K + rank)) across
    every ranked list the doc appears in. Chunks found by both vector
    similarity and keyword search naturally rank higher than chunks found by
    only one."""
    scores: dict[int, float] = {}
    chunk_map: dict[int, DocumentChunk] = {}
    vector_distance_by_id: dict[int, float] = {}

    for rank, (chunk, distance) in enumerate(vector_rows, start=1):
        scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (RRF_K + rank)
        chunk_map[chunk.chunk_id] = chunk
        vector_distance_by_id[chunk.chunk_id] = float(distance)

    for rank, (chunk, _rank_score) in enumerate(keyword_rows, start=1):
        scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (RRF_K + rank)
        chunk_map[chunk.chunk_id] = chunk

    ranked_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)[:top_k]
    return [
        RetrievedChunk(
            chunk_id=cid,
            card_name=chunk_map[cid].card_name,
            chunk_text=chunk_map[cid].chunk_text,
            page_number=chunk_map[cid].page_number,
            # Report the true cosine distance when available (keyword-only
            # hits get a synthetic distance derived from the fused score so
            # callers relying on "lower distance = closer" ordering still work).
            distance=vector_distance_by_id.get(cid, 1.0 - min(scores[cid], 1.0)),
        )
        for cid in ranked_ids
    ]


def retrieve_relevant_chunks(
    query: str,
    card_names: list[str] | None = None,
    top_k: int = 4,
    use_hybrid: bool = True,
) -> list[RetrievedChunk]:
    """Hybrid (keyword + vector) similarity search over document_chunks,
    optionally filtered to specific cards. Returns the top_k fused chunks per
    card if card_names is given (so every candidate card gets a fair chance
    to be retrieved), otherwise the global top_k.

    Set use_hybrid=False to fall back to pure vector search.
    """
    query_embedding = embed_query(query)
    pool_size = max(top_k * 3, 10)  # wider candidate pool per modality before fusion
    targets = card_names or [None]

    def _fetch_for_target(card_name: str | None) -> list[RetrievedChunk]:
        # Each target gets its own session — sessions aren't thread-safe, and
        # targets are independent, so this runs the per-card queries concurrently
        # instead of serializing N round trips to the database.
        session = get_session()
        try:
            vector_rows = _vector_candidates(session, query_embedding, card_name, pool_size)
            if not use_hybrid:
                return [
                    RetrievedChunk(
                        chunk_id=chunk.chunk_id, card_name=chunk.card_name, chunk_text=chunk.chunk_text,
                        page_number=chunk.page_number, distance=float(distance),
                    )
                    for chunk, distance in vector_rows[:top_k]
                ]
            keyword_rows = _keyword_candidates(session, query, card_name, pool_size)
            return _fuse_rrf(vector_rows, keyword_rows, top_k)
        finally:
            session.close()

    if len(targets) == 1:
        return _fetch_for_target(targets[0])

    results: list[RetrievedChunk] = []
    with ThreadPoolExecutor(max_workers=min(len(targets), 8)) as executor:
        for chunks in executor.map(_fetch_for_target, targets):
            results.extend(chunks)
    return results


def list_known_card_names() -> list[str]:
    session = get_session()
    try:
        rows = session.query(DocumentChunk.card_name).distinct().all()
        return sorted(r[0] for r in rows)
    finally:
        session.close()
