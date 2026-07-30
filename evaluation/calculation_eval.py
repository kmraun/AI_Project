# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Runs the sample_queries.csv questions through the full agent and checks:
- spend extraction correctness (category/amount) vs golden data
- whether required exclusion/cap mentions appear when expected
- whether a clarification was asked when expected

Run: python -m evaluation.calculation_eval
"""

import csv
from pathlib import Path

from agents.graph import run_query

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_queries():
    with open(DATA_DIR / "sample_queries.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_golden():
    with open(DATA_DIR / "golden_answers.csv", encoding="utf-8") as f:
        return {row["id"]: row for row in csv.DictReader(f)}


def run_eval():
    queries = load_queries()
    golden = load_golden()

    total = len(queries)
    category_correct = 0
    amount_correct = 0
    clarification_correct = 0
    exclusion_mention_correct = 0
    cap_mention_correct = 0

    rows = []
    for q in queries:
        result = run_query(q["query"])
        g = golden[q["id"]]

        cat_ok = (result.get("spend_category") or "unknown") == q["expected_category"]
        category_correct += cat_ok

        expected_amount = float(q["expected_amount"]) if q["expected_amount"] else None
        amount_ok = result.get("spend_amount") == expected_amount
        amount_correct += amount_ok

        expects_clarification = g["should_ask_clarification"] == "True"
        # A clarification can show up either as the old single_transaction
        # missing_information flag, or as a paused LangGraph interrupt()
        # (used by transfer_strategy's goal/confirmation questions).
        got_clarification = bool(result.get("missing_information")) or bool(result.get("__interrupt__"))
        clarification_ok = expects_clarification == got_clarification
        clarification_correct += clarification_ok

        answer_lower = (result.get("final_answer") or "").lower()
        expects_exclusion = g["should_mention_exclusion"] == "True"
        exclusion_ok = (
            (not expects_exclusion)
            or "exclu" in answer_lower
            or "not enough information" in answer_lower
            or "do not have enough" in answer_lower
        )
        exclusion_mention_correct += exclusion_ok

        expects_cap = g["should_mention_cap"] == "True"
        cap_ok = (not expects_cap) or ("cap" in answer_lower)
        cap_mention_correct += cap_ok

        rows.append(
            dict(
                id=q["id"], query=q["query"], category_ok=cat_ok, amount_ok=amount_ok,
                clarification_ok=clarification_ok, exclusion_ok=exclusion_ok, cap_ok=cap_ok,
            )
        )

    print(f"Category extraction accuracy: {category_correct}/{total}")
    print(f"Amount extraction accuracy:   {amount_correct}/{total}")
    print(f"Clarification behavior match: {clarification_correct}/{total}")
    print(f"Exclusion mention match:      {exclusion_mention_correct}/{total}")
    print(f"Cap mention match:            {cap_mention_correct}/{total}")

    print("\nPer-question detail:")
    for r in rows:
        flags = "".join(
            "Y" if r[k] else "N" for k in ("category_ok", "amount_ok", "clarification_ok", "exclusion_ok", "cap_ok")
        )
        print(f"  [{flags}] #{r['id']}: {r['query'][:70]}")

    return rows


if __name__ == "__main__":
    run_eval()
