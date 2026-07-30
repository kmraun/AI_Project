# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Lightweight hallucination check: for each generated answer, verifies that
every reward VALUE (Rs. amount) claimed in the text was actually produced by
the calculator tool for that query (i.e. appears in card_results), rather than
invented by the LLM.

This is a heuristic check suited to a small MVP, not a full faithfulness
metric. Run: python -m evaluation.hallucination_eval
"""

import re

from agents.graph import run_query

QUERIES = [
    "I am spending Rs.50,000 on flights.",
    "I am paying Rs.25,000 insurance premium.",
    "I am spending Rs.20,000 on dining.",
]


def extract_rupee_numbers(text: str) -> set[float]:
    numbers = set()
    for match in re.findall(r"Rs\.?\s?([\d,]+(?:\.\d+)?)", text):
        try:
            numbers.add(float(match.replace(",", "")))
        except ValueError:
            continue
    return numbers


def run_eval():
    for query in QUERIES:
        result = run_query(query)
        if result.get("missing_information"):
            print(f"[SKIP] '{query}': agent asked for clarification (no numbers to check).")
            continue

        computed_values = {1, 0.5}  # common point-valuation assumptions (Rs.1/point, Rs.0.5 cashback conv.)
        for r in result.get("card_results", []):
            computed_values.add(round(r["reward_value_inr"], 2))
            computed_values.add(round(r["reward_value_inr"]))
            computed_values.add(round(r["raw_points_or_percent"], 2))
            if r.get("cap_value"):
                computed_values.add(round(r["cap_value"]))
            # reward_base denominators (e.g. "per Rs.150") and any numbers quoted from the
            # grounded milestone_condition text are legitimate, not hallucinated.
            for text in (r.get("reward_unit", ""), r.get("milestone_condition") or ""):
                computed_values.update(float(n.replace(",", "")) for n in re.findall(r"[\d,]+(?:\.\d+)?", text))
        computed_values.add(round(result.get("spend_amount") or 0))

        claimed_values = extract_rupee_numbers(result["final_answer"])
        # allow values close to a computed one (rounding in prose) or the spend amount itself
        suspicious = [
            v for v in claimed_values
            if not any(abs(v - c) <= max(1, 0.02 * c) for c in computed_values)
        ]

        status = "PASS" if not suspicious else "REVIEW"
        print(f"[{status}] '{query}': claimed Rs. values={sorted(claimed_values)}")
        if suspicious:
            print(f"         not directly traceable to calculator output: {suspicious}")


if __name__ == "__main__":
    run_eval()
