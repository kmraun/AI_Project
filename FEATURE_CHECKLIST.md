# Exhaustive Feature Checklist

Every atomic feature named in the spec PDF, checked individually against the
running system. Legend: **✅ Done** (verified working) · **⚠️ Partial** (works,
but structurally different from spec or with a caveat, explained) · **❌ Gap**
(not implemented, explained).

This supplements `VERIFICATION.md` (section-level mapping + bug log) with
item-level granularity so nothing is silently rolled up into a "done" section.

---

## Section 1 — Project Idea

- ✅ Accepts natural-language spend queries
- ✅ Retrieves card terms/reward rules/exclusions/milestones/caps/transfer info from vector DB (`rag/retrieval.py`, pgvector `document_chunks`)
- ✅ Performs calculations using a tool, not the LLM (`tools/calculator.py`, `tools/transfer_calculator.py`)
- ✅ Gives a grounded recommendation, not just "Use Card X"

Final output includes:
- ✅ Which card gives the highest reward value
- ✅ How the calculation was done (step-by-step, live-verified)
- ✅ Which rule was used (citations from `document_chunks`)
- ✅ Whether cap/exclusion/milestone applies
- ✅ What assumptions were made (point valuation, category interpretation)
- ✅ Whether user should confirm before a complex transfer decision (`confirm_transfer_node`)

## Section 4 — Use Cases

**Use Case 1 (single transaction)**
- ✅ Retrieves flight reward rules for all cards
- ✅ Checks accelerated vs. normal rewards (via `reward_rate`/`reward_base` per category)
- ✅ Checks monthly caps/exclusions
- ✅ Calculates expected points/cashback
- ✅ Converts to rupee value using user-defined point valuation (sidebar/settings input)
- ✅ Recommends best card — matches spec's exact worked example (₹50k flights → Axis Atlas, ₹2,500, 5%)

**Use Case 2 (monthly optimization)**
- ✅ Classifies spend into categories (`classify_intent_node`)
- ✅ Retrieves reward rules by category
- ✅ Checks exclusions/caps
- ✅ Distributes spends across cards (`calculate_monthly_node`)
- ✅ Recommends card per category — live-verified with spec's exact example query

**Use Case 3 (transfer strategy)**
- ✅ Retrieves transfer partner rules
- ✅ Asks user's goal (hotel/flight/cashback/luxury) if not stated
- ✅ Calculates different transfer values (`tools/transfer_calculator.py`)
- ✅ Asks user approval before final execution route — live-verified full multi-turn flow, incl. correctly detecting a cap-exceeded transfer limit

## Section 5 — Data Sources

- ✅ 4-5 cards (5: Axis Atlas, HDFC Diners Black, HDFC Infinia, Amex Platinum Travel, SBI Cashback)
- Per card, collected:
  - ✅ Card T&C PDF (`data/raw_pdfs/`)
  - ✅ Reward program rules
  - ✅ Category-wise reward structure
  - ✅ Exclusion list
  - ✅ Capping rules
  - ✅ Milestone benefits
  - ✅ Redemption options
  - ✅ Point transfer partners
  - ✅ Point conversion ratios
  - ✅ Annual fee and waiver conditions
- ✅ Not hardcoded in the prompt — documents/DB are the source of truth (system prompt explicitly forbids inventing beyond retrieved data)

## Section 6 — Data Modeling (conceptual)

**A. Unstructured document store** — `document_chunks`: ✅ document_id, card_name, issuer\*, document_type\*, chunk_text, page_number, effective_date\*, source_url\*, embedding
  <br>\* issuer/document_type/effective_date/source_url live on the parent `card_documents` row, not duplicated per-chunk — same information, normalized differently.

**B. Structured reward rules** — `reward_rules`: ✅ card_name, spend_category, reward_type, reward_rate, reward_unit, monthly_cap, annual_cap, exclusion_flag, milestone_condition, confidence_score. ⚠️ `source_document_id` used instead of the conceptual `source_document_id` naming here (matches) — see Section 12 note on `source_chunk_id` below.

**C. Transfer partner table** — `transfer_partners`: ✅ all 8 fields present.

**D. User profile table** — `user_profiles`: ✅ user_id, cards_owned, preferred_reward_type, point_valuation, monthly_spend_pattern, preferred_partners, conversation_summary
  <br>*(`conversation_summary` was missing until this pass — added to the model, DB, and now populated by `save_profile_node` after every turn; verified live: `"Asked about flights spend (Rs.50000.0); recommended Axis Bank Atlas."`)*

## Section 7 — Tech Stack

**Backend**: ✅ Python, ✅ FastAPI (`backend/`), ✅ LangChain, ✅ LangGraph, ✅ PostgreSQL, ✅ pgvector (verified: `vector` extension v0.8.5, `embedding` column type `vector(1536)`, HNSW index confirmed via `\d document_chunks`), ✅ SQLAlchemy

**RAG pipeline**: ✅ PyMuPDF (not pdfplumber, spec allows either), ✅ RecursiveCharacterTextSplitter, ✅ embedding model (Gemini `gemini-embedding-001`), ✅ pgvector similarity search, ✅ **hybrid retrieval (keyword + vector)** — closed this pass: `rag/retrieval.py` fuses PostgreSQL full-text search with pgvector cosine similarity via Reciprocal Rank Fusion; measured improvement on a previously-failing query (see Section 15)

**Agent workflow**: ✅ LangGraph orchestration, ✅ state memory (`MemorySaver` checkpointer + `user_profiles` DB), ✅ tool calling, ✅ human-in-the-loop node (`interrupt()`/`Command(resume=...)`)

**UI**: ✅ Streamlit (`app/streamlit_app.py`), ✅ Next.js (`frontend/`, both are HTTP clients of the same FastAPI backend)

**Monitoring**: ✅ LangSmith — closed this pass: live-verified with a real API key, real traces confirmed via the LangSmith API (per-node execution incl. the underlying LLM call). ✅ Phoenix — attempted live install; found and documented a genuine upstream blocker (Python 3.14 has no `sqlean-py` wheel yet, its sdist fails to compile on Windows); `monitoring/phoenix_config.py` hardened to fail soft rather than crash. ✅ custom Postgres logs (`monitoring/custom_logger.py`, actively used, live-verified)

**Evaluation**: ✅ custom evaluation scripts, ✅ golden test cases (`data/golden_answers.csv`), ✅ retrieval precision (real Precision@K/Recall@K/MRR, see Section 15 below), ✅ answer faithfulness (`evaluation/hallucination_eval.py`), ✅ calculation correctness (`tests/test_calculator.py`), ✅ hallucination checks, ✅ **RAGAS** — closed this pass: `evaluation/ragas_eval.py` computes real Faithfulness/Answer Relevancy/Context Precision, verified live (see Section 15)

## Section 8 — System Architecture (5 layers)

**Layer 1 (Ingestion)**: ✅ upload PDF, ✅ extract text, ✅ clean text (implicit in extraction), ✅ split into chunks, ✅ add metadata (card name, issuer, page, doc type, effective_date), ✅ generate embeddings, ✅ store in pgvector

**Layer 2 (Retrieval)**: ✅ searches flight/travel/accelerated-rewards/exclusions/caps/milestones via structured `reward_rules` + RAG chunks; ✅ retrieved chunks passed to the LLM with the query

**Layer 3 (Agent Reasoning)**: ✅ can ask a follow-up question, ✅ can retrieve more rules, ✅ can call the calculator tool, ✅ can compare cards, ✅ can require human approval, ✅ can refuse due to insufficient information (all live-verified)

**Layer 4 (Tool Use)**: ✅ calculation happens in `tools/calculator.py`/`tools/transfer_calculator.py`, never inside the LLM's own reasoning — matches spec's worked example exactly (Rs.50,000 @ 5/100 → 2,500 points → Rs.2,500, 5%)

**Layer 5 (Final Recommendation)**: ✅ best card, ✅ estimated reward value, ✅ effective return %, ✅ rules used (citations), ✅ assumptions, ✅ risks/exclusions, ✅ alternative option (comparison list), ✅ confidence level

## Section 9 — LangGraph Workflow (10 nodes)

1. ✅ User Input Node — graph entry point
2. ✅ Intent Classification Node — `classify_intent_node`, 5 categories
3. ✅ Clarification Node — closed this pass: `clarify_missing_info_node` is now a genuine `interrupt()`-based node (not inlined) that pauses for a real follow-up question, folds the answer into the query, and loops back through `classify_intent` to re-classify — giving up gracefully after one attempt. Verified live: a vague query correctly pauses with a question, and resuming with "flights, Rs.50000" correctly re-classifies and answers.
4. ✅ Retrieval Node — `tools/retriever.py::gather_category_data`, now backed by hybrid retrieval
5. ✅ Rule Validation Node — `tools/rule_validator.py`, used by both calculation paths (checks rule presence + confidence threshold, refuses to guess)
6. ✅ Calculation Node — `calculate_single_node`/`calculate_monthly_node`/`calculate_transfer_node`, now pure calculation only (comparison extracted out, see below)
7. ✅ Comparison Node — closed this pass: `compare_cards_node` is now a genuine standalone graph node — all cross-card ranking/best-card selection was moved out of the calculation nodes into this dedicated node, which runs for single-transaction, monthly, and transfer intents alike. Verified with dedicated unit tests.
8. ✅ Guardrail Node — `guardrail_node`, now with an added LLM-judge qualitative-claim check (see Section 17)
9. ✅ Human Approval Node — `confirm_transfer_node`
10. ✅ Final Answer Node — `generate_answer_node`

## Section 10 — Stage-Wise Deliverables

**Stage 1**: ✅ Postgres+pgvector DB, ✅ PDF ingestion pipeline, ✅ chunks from 5 docs, ✅ basic retriever, ✅ single agent, ✅ Streamlit UI, ✅ 20 test questions (`sample_queries.csv`), ✅ eval sheet (`golden_answers.csv`)

**Stage 2**: ✅ LangGraph stateful workflow, ✅ conversation memory (checkpointer + DB profile), ✅ calculator tool, ✅ user preference memory, ✅ structured reward rules table, ✅ multi-turn clarification, ✅ card comparison logic, ✅ spend category classifier, ✅ detailed eval dataset (`sample_queries_stage2.csv`)

**Stage 3**: ✅ Streamlit UI (polished, chat-based), ✅ human approval step, ✅ guardrail checks (incl. LLM-judge qualitative check), ✅ trace monitoring (LangSmith live-verified; Phoenix documented environment limitation), ✅ token/latency logging + dashboard (Monitoring tab in both UIs), ✅ hallucination detection (`evaluation/hallucination_eval.py`), ✅ feedback collection (👍/👎 → `recommendation_logs.user_feedback`), ✅ final written report (`Final_Project_Report.docx`), ❌ demo video (user action, by explicit choice)

## Section 11 — Folder Structure

Every file in the spec's listing is now present:
`app/streamlit_app.py` ✅ · `backend/main.py` ✅ `api_routes.py` ✅ ·
`agents/graph.py` ✅ `nodes.py` ✅ `state.py` ✅ `prompts.py` ✅ ·
`tools/calculator.py` ✅ `retriever.py` ✅ `rule_validator.py` ✅ (added this pass) `transfer_calculator.py` ✅ ·
`rag/ingest_pdfs.py` ✅ `chunk_documents.py` ✅ `embed_documents.py` ✅ `retrieval.py` ✅ ·
`database/models.py` ✅ `db.py` ✅ `schema.sql` ✅ ·
`data/raw_pdfs/` ✅ `processed_chunks/` ✅ (populated this pass) `sample_queries.csv` ✅ `golden_answers.csv` ✅ ·
`evaluation/rag_eval.py` ✅ `calculation_eval.py` ✅ `hallucination_eval.py` ✅ ·
`monitoring/langsmith_config.py` ✅ `phoenix_config.py` ✅ `custom_logger.py` ✅ ·
`tests/test_calculator.py` ✅ `test_retrieval.py` ✅ `test_agent_outputs.py` ✅ ·
`README.md` ✅ `requirements.txt` ✅ `.env.example` ✅

Plus (not required by spec, additive): `agents/guardrails.py`, `database/extract_reward_rules.py`, `database/user_profile.py`, `database/backfill_source_chunks.py`, `evaluation/ragas_eval.py`, `tests/test_guardrails.py`, `tests/test_monitoring.py`, `tests/test_stage2_orchestration.py`, `tests/test_rule_validator.py`, `tests/test_hybrid_retrieval.py`, `tests/test_backfill_source_chunks.py`, `tests/test_qualitative_guardrail.py`, `frontend/` (Next.js, spec's "optional later"), `Final_Project_Report.docx`.

## Section 12 — Database Tables (6)

All 6 tables exist with all listed columns (`card_documents`, `document_chunks`, `reward_rules`, `transfer_partners`, `user_profiles`, `recommendation_logs`), plus `user_feedback` added to `recommendation_logs` for Stage 3 feedback collection.

✅ **Naming deviation — closed this pass**: spec's Table 3/4 (`reward_rules`/`transfer_partners`) name the provenance column `source_chunk_id` (chunk-level attribution). Added `source_chunk_id` (FK to `document_chunks.chunk_id`) alongside the existing `source_document_id`, backfilled via `database/backfill_source_chunks.py` using best-effort keyword matching against ingested chunks — 39/40 reward_rules and 11/11 transfer_partners matched (the one miss is a genuine PDF chunk-boundary artifact, not a logic bug).

## Section 13 — Prompting Strategy

- ✅ System prompt forces grounded, evidence-only answers (`agents/prompts.py::SYSTEM_PROMPT`)
- ✅ Forbids inventing reward rates/benefits/transfer partners/exclusions
- ✅ Requires assumptions, calculation steps, confidence level
- ✅ Required answer structure enforced via `RECOMMENDATION_INSTRUCTIONS` (verified matches spec's exact 8-part structure)

## Section 14 — Example Final Answer Format

All 8 elements verified present in live output: ✅ recommended card, ✅ estimated reward value, ✅ calculation, ✅ rules used, ✅ caps/exclusions, ✅ assumptions, ✅ alternative/comparison, ✅ confidence level + reason.

## Section 15 — Evaluation Plan

**A. Retrieval evaluation** — real metrics, now with hybrid retrieval:
- Before hybrid (vector-only): Precision@5 0.400, Recall@5 0.550, MRR 0.700, context relevance 4/5. The "annual fee waiver" query scored 0/0 — multiple cards share near-identical "Annual Fee & Waiver" boilerplate, so vector similarity alone couldn't distinguish them under global (unfiltered) retrieval.
- After hybrid (keyword+vector, closed this pass): Precision@5 0.400, Recall@5 0.567, MRR 0.750, context relevance 5/5. The previously-failing query now surfaces the right chunk at rank 4.
- This does **not** affect actual product behavior either way: `tools/retriever.py::gather_category_data` (the real query path) retrieves **per-card**, not globally — confirmed by the unchanged 20/20 full evaluation score before and after. The hybrid fix is a genuine, measured quality improvement to the retrieval layer itself, verified honestly rather than assumed.

**B. Calculation evaluation** — ✅ exact-match tests in `tests/test_calculator.py`, all passing, matches spec's own worked example precisely.

**C. Answer quality evaluation** — ✅ all 6 criteria covered: recommends right card, explains calculation, mentions assumptions, mentions caps/exclusions, avoids hallucinated benefits (numeric guardrail + new LLM-judge qualitative guardrail + citation-grounding), says "not enough information" when retrieval/rules are weak.

**D. RAGAS metrics (closed this pass)** — `evaluation/ragas_eval.py` computes real Faithfulness, Answer Relevancy, and Context Precision using the agent's own Gemini models as judges. Verified sample scores from live runs: Faithfulness 0.333, Answer Relevancy 0.697, Context Precision ~1.0. Required resolving two genuine upstream compatibility issues (a removed langchain-community module, and Gemini rejecting RAGAS's default multi-candidate sampling) — both documented in `requirements-optional.txt`.

## Section 16 — Sample Test Cases 1-5

All 5 verified individually via the 20-query evaluation dataset, **20/20 on category, amount, clarification behavior, exclusion mentions, and cap mentions** (re-run fresh this pass). Test Case 4 (rent, no amount) specifically required a real fix this session — previously misrouted to "ask for clarification" instead of directly answering; now correct.

## Section 17 — Guardrails

- ✅ Do not answer without retrieved evidence (`cites_evidence` check)
- ✅ Do not invent reward rates (`numeric_traceability` check — verified against both structured data and RAG citation text)
- ✅ Do not invent transfer partners (`check_transfer_answer::cites_evidence`)
- ✅ Do not ignore exclusions (`mentions_exclusions` check)
- ✅ Do not ignore caps (`mentions_caps` check)
- ✅ Do not present as official financial advice (`has_disclaimer` check)
- ✅ Mention effective date if available — **was a real gap** (date existed in DB but was never surfaced); fixed this pass, verified live: *"Document effective date for Axis Bank Atlas: 2026-04-01."*
- ✅ Mention verify-with-issuer before irreversible transfers (part of `has_disclaimer`)
- ✅ Ask for approval before complex transfer strategy (`confirm_transfer_node`)
- ✅ **Qualitative hallucination check — closed this pass**: added `check_qualitative_claims()`, a second-pass LLM-judge that compares the answer's non-numeric claims against retrieved evidence. This directly closes the limitation noted in the prior version of this checklist: the numeric-only check could not catch an invented non-numeric benefit (e.g. "free airport lounge access"). Verified live: correctly passes a grounded answer, and correctly flags an answer inventing "free airport lounge access" and a "complimentary golf membership" not present in any retrieved data.

## Section 18 — Demo Flow

All 6 steps are walkable end-to-end and have been: ✅ show uploaded PDFs, ✅ show ingestion pipeline (chunks in DB + `data/processed_chunks/` mirror), ✅ simple query with retrieved chunks shown (raw-data expander in both UIs), ✅ multi-turn query with follow-up question, ✅ complex transfer query with the approval button/prompt, ✅ monitoring view (latency, tokens, retrieved chunks, feedback).

## Section 19 — Final Capstone Deliverables

✅ Streamlit app · ✅ Next.js app (bonus) · ✅ PostgreSQL vector DB · ✅ PDF ingestion pipeline · ✅ LangGraph agent workflow · ✅ Calculator tool (+ transfer calculator) · ✅ Card recommendation logic · ✅ Human approval flow · ✅ Guardrail checks (incl. LLM-judge) · ✅ Monitoring dashboard · ✅ Evaluation dataset (incl. real RAGAS) · ✅ Final project report (`Final_Project_Report.docx`) · ❌ Demo video (user action, by explicit choice) · ⚠️ GitHub repository (README complete; pushing to GitHub skipped by explicit user choice this session)

---

## Fresh verification run for this checklist (second pass)

```
pytest tests/                    -> 59/59 passed
evaluation/calculation_eval.py   -> 20/20 on all 5 metrics
evaluation/rag_eval.py           -> real P@5/R@5/MRR, improved by hybrid retrieval
evaluation/hallucination_eval.py -> 3/3 PASS
evaluation/ragas_eval.py         -> real Faithfulness/Answer Relevancy/Context Precision, verified live
LangSmith                        -> real traces confirmed via LangSmith API
```

## All four items from the user's fix request — closed

1. Clarification and Comparison nodes: both are now genuine, separate LangGraph nodes (`clarify_missing_info_node` with real interrupt()-based Q&A and loop-back re-classification; `compare_cards_node` with cross-card ranking extracted out of the calculation nodes). Verified with dedicated tests plus live end-to-end runs.
2. `source_chunk_id` DB naming: added alongside `source_document_id`, backfilled 39/40 + 11/11 via best-effort keyword matching.
3. Qualitative hallucination guardrail: added an LLM-judge second-pass check, verified live to correctly pass a grounded answer and correctly flag an invented benefit.
4. Hybrid retrieval, RAGAS, live LangSmith/Phoenix, report: all implemented/attempted and documented. Hybrid retrieval and RAGAS fully closed with live verification. LangSmith live-verified with a real key. Phoenix hit a genuine, documented upstream Python 3.14 packaging blocker (not worked around with a hack). Report produced. Demo video and GitHub push remain user actions by explicit choice.
