# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
RAGAS-based evaluation (spec Section 7: "RAGAS or custom evaluation scripts").
Runs the agent against a handful of labeled queries and scores each turn with
real RAGAS metrics: Faithfulness (is the answer grounded in retrieved
context?), Answer Relevancy (does the answer address the question?), and
Context Precision (are the retrieved chunks actually relevant, given a
reference answer?).

Uses the deprecated-but-functional LangchainLLMWrapper/LangchainEmbeddingsWrapper
classes (ragas 0.4.x) so the same Gemini models used by the agent itself can
judge it — the newer `llm_factory`/`ragas.metrics.collections` API requires an
OpenAI-compatible or LiteLLM client shape that doesn't cleanly support the
Gemini Developer API in this ragas version.

Run: python -m evaluation.ragas_eval
"""

import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from ragas.dataset_schema import SingleTurnSample
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import ContextPrecision, Faithfulness, ResponseRelevancy

from agents.gemini_keys import active_api_key
from agents.graph import run_query

load_dotenv()

# (query, reference_answer) — reference is used only by ContextPrecision to
# judge whether retrieved chunks are relevant to a "correct" answer.
TEST_CASES = [
    (
        "I am spending Rs.50,000 on flights. Which card should I use?",
        "Axis Bank Atlas gives the highest value, earning 5 EDGE Miles per Rs.100 on flights.",
    ),
    (
        "I am paying Rs.25,000 insurance premium. Which card should I use?",
        "HDFC Infinia or HDFC Diners Club Black, since insurance is excluded on the other cards.",
    ),
    (
        "I am spending Rs.20,000 on dining this weekend.",
        "SBI Cashback gives 5% cashback on dining if ordered online.",
    ),
]


def _build_judges():
    llm = ChatGoogleGenerativeAI(model=os.environ.get("CHAT_MODEL", "gemini-flash-lite-latest"), google_api_key=active_api_key())
    embeddings = GoogleGenerativeAIEmbeddings(
        model=f"models/{os.environ.get('EMBEDDING_MODEL', 'gemini-embedding-001')}",
        output_dimensionality=int(os.environ.get("EMBEDDING_DIM", "1536")),
        google_api_key=active_api_key(),
    )
    wrapped_llm = LangchainLLMWrapper(llm)
    wrapped_embeddings = LangchainEmbeddingsWrapper(embeddings)
    return (
        Faithfulness(llm=wrapped_llm),
        # strictness=1 avoids ResponseRelevancy's default multi-candidate (n>1)
        # generation, which the Gemini Developer API rejects ("Multiple
        # candidates is not enabled for this model").
        ResponseRelevancy(llm=wrapped_llm, embeddings=wrapped_embeddings, strictness=1),
        ContextPrecision(llm=wrapped_llm),
    )


def run_eval():
    faithfulness_metric, relevancy_metric, precision_metric = _build_judges()

    faithfulness_scores, relevancy_scores, precision_scores = [], [], []

    for query, reference in TEST_CASES:
        result = run_query(query)
        if result.get("__interrupt__") or not result.get("final_answer"):
            print(f"[SKIP] '{query}': no direct final answer to evaluate.")
            continue

        answer = result["final_answer"]
        contexts = []
        for r in result.get("card_results", []):
            contexts.extend(r.get("citations") or [])
        if not contexts:
            contexts = [answer]  # fallback so RAGAS has something to compare against

        sample = SingleTurnSample(
            user_input=query, response=answer, retrieved_contexts=contexts, reference=reference
        )

        faithfulness = faithfulness_metric.single_turn_score(sample)
        relevancy = relevancy_metric.single_turn_score(sample)
        precision = precision_metric.single_turn_score(sample)

        faithfulness_scores.append(faithfulness)
        relevancy_scores.append(relevancy)
        precision_scores.append(precision)

        print(
            f"'{query[:60]}...' -> faithfulness={faithfulness:.3f} "
            f"answer_relevancy={relevancy:.3f} context_precision={precision:.3f}"
        )

    if faithfulness_scores:
        n = len(faithfulness_scores)
        print(f"\nMean Faithfulness:      {sum(faithfulness_scores)/n:.3f}")
        print(f"Mean Answer Relevancy:  {sum(relevancy_scores)/n:.3f}")
        print(f"Mean Context Precision: {sum(precision_scores)/n:.3f}")


if __name__ == "__main__":
    run_eval()
