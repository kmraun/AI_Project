# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Retrieval evaluation (spec Section 15.A): Precision@K, Recall@K, MRR, and a
context-relevance keyword check, computed against a small labeled query set.

"Relevant" for a query is defined as: any chunk belonging to the query's
expected card. This lets us measure whether global (cross-card) vector search
surfaces the right card's chunks near the top, not just whether a per-card
filtered search finds *something* on-topic.

Run: python -m evaluation.rag_eval
"""

from database.db import get_session
from database.models import DocumentChunk
from rag.retrieval import retrieve_relevant_chunks

TOP_K = 5

# (query, expected_card, keywords expected to appear in a relevant chunk)
TEST_CASES = [
    ("Rs.50,000 flight spend on Axis Atlas", "Axis Bank Atlas", ["flight", "travel"]),
    ("insurance premium payment rewards", "HDFC Infinia", ["insurance"]),
    ("hotel transfer partner points", "HDFC Diners Club Black", ["transfer", "partner", "marriott", "hotel"]),
    ("cashback on groceries", "SBI Cashback", ["cashback", "grocer"]),
    ("annual fee waiver", "Amex Platinum Travel", ["annual fee", "waiver"]),
]


def _relevant_chunk_count(card_name: str) -> int:
    session = get_session()
    try:
        return session.query(DocumentChunk).filter_by(card_name=card_name).count()
    finally:
        session.close()


def run_eval():
    precisions, recalls, reciprocal_ranks, relevance_hits = [], [], [], []

    for query, expected_card, keywords in TEST_CASES:
        # Global (cross-card) retrieval — the real test of whether vector
        # search ranks the right card's chunks above other cards' chunks.
        chunks = retrieve_relevant_chunks(query, card_names=None, top_k=TOP_K)
        total_relevant = _relevant_chunk_count(expected_card)

        relevant_flags = [c.card_name == expected_card for c in chunks]
        hits = sum(relevant_flags)

        precision_at_k = hits / len(chunks) if chunks else 0.0
        recall_at_k = hits / total_relevant if total_relevant else 0.0
        rank_of_first_hit = next((i + 1 for i, flag in enumerate(relevant_flags) if flag), None)
        reciprocal_rank = (1 / rank_of_first_hit) if rank_of_first_hit else 0.0

        # Context relevance: does the top-ranked relevant chunk actually contain
        # an expected keyword (guards against retrieving the right card but the
        # wrong section of its document)?
        top_relevant_text = next((c.chunk_text.lower() for c in chunks if c.card_name == expected_card), "")
        context_relevant = any(kw.lower() in top_relevant_text for kw in keywords)

        precisions.append(precision_at_k)
        recalls.append(recall_at_k)
        reciprocal_ranks.append(reciprocal_rank)
        relevance_hits.append(context_relevant)

        status = "PASS" if rank_of_first_hit == 1 and context_relevant else ("REVIEW" if hits else "FAIL")
        print(
            f"[{status}] '{query}' -> expected {expected_card}: "
            f"precision@{TOP_K}={precision_at_k:.2f} recall@{TOP_K}={recall_at_k:.2f} "
            f"rank_of_first_hit={rank_of_first_hit} context_relevant={context_relevant}"
        )

    n = len(TEST_CASES)
    print(f"\nMean Precision@{TOP_K}: {sum(precisions)/n:.3f}")
    print(f"Mean Recall@{TOP_K}:    {sum(recalls)/n:.3f}")
    print(f"MRR:                    {sum(reciprocal_ranks)/n:.3f}")
    print(f"Context relevance:      {sum(relevance_hits)}/{n}")


if __name__ == "__main__":
    run_eval()
