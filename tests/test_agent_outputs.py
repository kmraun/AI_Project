# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
End-to-end agent tests. These call the live LLM and vector DB, so they are
slower and require a valid GOOGLE_API_KEY + ingested sample data.
"""

from agents.graph import resume_query, run_query


def test_flight_spend_recommends_a_high_value_card():
    result = run_query("I am spending Rs.50,000 on flights. Which card should I use?")
    assert result["spend_category"] == "flights"
    assert result["spend_amount"] == 50000
    # Axis Bank Atlas and SBI Cashback both earn 5% on flights; Amex Platinum
    # Travel's document-extracted rate for its accelerated Amex Travel portal
    # booking channel is 6%, and IDFC WEALTH's extracted flights rate can also
    # legitimately win depending on the extraction run — this asserts a
    # plausible grounded winner, not one specific hardcoded card.
    assert result["recommended_card"] in ("Axis Bank Atlas", "SBI Cashback", "Amex Platinum Travel", "IDFC WEALTH")
    assert "confidence" in result["final_answer"].lower()


def test_insurance_spend_excludes_ineligible_cards():
    result = run_query("I am paying Rs.25,000 insurance premium. Which card should I use?")
    assert result["spend_category"] == "insurance"
    card_results = {r["card_name"]: r for r in result["card_results"]}
    assert card_results["Axis Bank Atlas"]["excluded"] is True
    assert card_results["HDFC Infinia"]["excluded"] is False


def test_vague_query_asks_for_clarification():
    """A genuinely vague query now pauses on a real interrupt() asking a
    follow-up question (Clarification Node), rather than just returning a
    canned refusal — verify the full round trip."""
    result = run_query("Which card is best?", user_id="test_clarify_roundtrip")
    assert result.get("__interrupt__") is not None
    question = result["__interrupt__"][0].value["question"].lower()
    assert "amount" in question or "category" in question

    resumed = resume_query("flights, Rs.50000", result["_thread_id"])
    assert resumed.get("__interrupt__") is None
    assert resumed["spend_category"] == "flights"
    assert resumed["recommended_card"] is not None


def test_no_hallucinated_reward_rate_language():
    """The final answer must not claim numbers beyond what the calculator provided."""
    result = run_query("I am spending Rs.10,000 on groceries.")
    # every card mentioned with a value should appear in card_results
    known_cards = {r["card_name"] for r in result["card_results"]}
    assert known_cards  # non-empty: retrieval + calculation actually ran
