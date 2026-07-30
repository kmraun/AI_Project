# Requirement Verification & Planning

This document maps every section of `Capstone Project- Intelligent Credit Card &
Rewards Optimization Agent.pdf` to what's actually implemented, with evidence
(file paths, test names, live-query results) — not just a status claim. It has
been updated across two verification passes; the second pass specifically
targeted every item previously marked ⚠️ or ❌ and closed as many as were
feasible in this environment.

Last verified: 2026-07-29, second pass. 59/59 pytest passing, 20/20 on all
five metrics of the full evaluation dataset, real RAGAS metrics computed, real
LangSmith traces confirmed via API, hybrid retrieval measurably improved
retrieval quality.

## Section-by-section mapping

| Spec section | Requirement | Status | Evidence |
|---|---|---|---|
| 1. Project Idea | Retrieve rules, calculate, grounded recommendation (not "use Card X") | Done | `agents/nodes.py` generate_answer_node produces structured answer with rule/calculation/assumptions/confidence |
| 2. Why strong capstone | RAG + reasoning + no hallucination | Done | Numeric guardrail + new LLM-judge qualitative guardrail; `evaluation/hallucination_eval.py` 3/3 pass |
| 4. Use Case 1 (single transaction) | Rs.50,000 flights -> grounded answer | Done | Matches spec's exact worked example (Axis Atlas, Rs.2,500, 5%) — verified live |
| 4. Use Case 2 (monthly optimization) | Multiple category+amount -> card-wise allocation | Done | `agents/nodes.py::calculate_monthly_node` + `compare_cards_node`; live-verified |
| 4. Use Case 3 (transfer strategy) | Ask goal, calculate, require confirmation | Done | `clarify_transfer_goal_node` + `confirm_transfer_node` (LangGraph `interrupt()`); live-verified full multi-turn flow incl. cap-exceeded detection |
| 5. Data Sources | 4-5 cards, structured fields incl. effective_date | Done | 5 synthetic cards; effective_date/source_url populated and now cited in live answers |
| 6. Data Modeling | Unstructured chunks + structured rules + transfer partners + user profile | Done | `database/models.py`: DocumentChunk, RewardRule, TransferPartner, UserProfile (incl. conversation_summary, added this pass) |
| 7. Tech Stack — Backend | Python/FastAPI/LangChain/LangGraph/PostgreSQL/pgvector/SQLAlchemy | Done | `backend/`, `agents/`, `database/` |
| 7. Tech Stack — RAG pipeline | PyMuPDF, RecursiveCharacterTextSplitter, embeddings, pgvector, hybrid retrieval | Done (closed this pass) | `rag/retrieval.py` now does real hybrid search: PostgreSQL full-text search (to_tsvector/ts_rank) fused with pgvector cosine similarity via Reciprocal Rank Fusion. Measured improvement: an "annual fee waiver" query that scored 0/0 under vector-only search now surfaces the right chunk at rank 4; context relevance improved from 4/5 to 5/5 |
| 7. Tech Stack — Agent workflow | LangGraph, state memory, tool calling, human-in-the-loop | Done | `agents/graph.py`, now 12 nodes (see Section 9 below) |
| 7. Tech Stack — UI | Streamlit, optional Next.js | Done (both) | `app/streamlit_app.py` and `frontend/` (Next.js), both HTTP clients of the same FastAPI backend |
| 7. Tech Stack — Monitoring | LangSmith, Phoenix, custom Postgres logs | Done | LangSmith live-verified this pass (real traces confirmed via LangSmith API with a real key); Phoenix documented environment limitation (see below); custom logging active |
| 7. Tech Stack — Evaluation | RAGAS or custom scripts, golden test cases | Done (closed this pass) | `evaluation/ragas_eval.py` computes real Faithfulness / Answer Relevancy / Context Precision using the agent's own Gemini models as judges, verified live |
| 8. System Architecture | 5 layers: ingestion, retrieval, reasoning, tool use, final answer | Done | Maps to `rag/ingest_pdfs.py` -> `rag/retrieval.py` (now hybrid) -> `agents/nodes.py` -> `tools/*.py` -> `generate_answer_node` |
| 9. LangGraph Workflow Design | 10 nodes incl. Rule Validation, Clarification, Comparison | Done (closed this pass) | All ten conceptual nodes are now real, separate graph nodes: `load_profile`, `classify_intent`, `clarify_missing_info` (genuine interrupt()-based clarification with loop-back re-classification, not a canned refusal), `calculate_single`/`calculate_monthly`/`calculate_transfer` (pure calculation only), `compare_cards` (a real standalone Comparison Node — ranking/best-card selection extracted out of the calculation nodes), `clarify_transfer_goal`, `confirm_transfer`, `generate_answer`, `guardrail_check`, `save_profile` |
| 9. Guardrail Node | Cites evidence, no invented rules, caps/exclusions mentioned, safe framing, reasonable confidence | Done (extended this pass) | `agents/guardrails.py` — 6 heuristic checks plus a new LLM-judge qualitative check (`check_qualitative_claims`) that catches invented non-numeric claims (verified live: correctly flagged an invented "free airport lounge access" claim that the numeric check alone would have missed) |
| 9. Human Approval Node | Confirm before transfer routing | Done | `confirm_transfer_node` |
| 10. Stage 1 MVP | RAG + single agent, 20 test Qs, eval sheet | Done | `data/sample_queries.csv` (20), `data/golden_answers.csv` |
| 10. Stage 2 | Memory, tool use, multi-turn clarification | Done | `database/user_profile.py` (now incl. conversation_summary), real interrupt()-based clarification |
| 10. Stage 3 | Human approval, guardrails, monitoring | Done | See above |
| 11. Folder Structure | Exact layout specified | Done | All spec-named files present, incl. `tools/rule_validator.py` (added prior pass) |
| 12. Database Tables | 6 tables | Done (closed this pass) | All 6 tables present; `source_chunk_id` (spec's literal column name) now added to reward_rules/transfer_partners alongside source_document_id, backfilled via best-effort keyword matching against ingested chunks (39/40 reward_rules, 11/11 transfer_partners matched) |
| 13. Prompting Strategy | Grounded system prompt, forced structure | Done | `agents/prompts.py::SYSTEM_PROMPT`, `RECOMMENDATION_INSTRUCTIONS` (now also instructs citing effective_date) |
| 14. Example Final Answer Format | Recommended card / calculation / why / comparison / assumptions / confidence | Done | Live-verified output matches this structure exactly, incl. effective date citation |
| 15. Evaluation Plan | Retrieval, calculation, answer-quality checks | Done | `evaluation/rag_eval.py` (real Precision@K/Recall@K/MRR), `evaluation/calculation_eval.py` (20/20 all 5 metrics), `evaluation/hallucination_eval.py` (3/3), `evaluation/ragas_eval.py` (real RAGAS metrics) |
| 16. Sample Test Cases 1-5 | Flights / insurance / hotel+transfer / rent / points-to-cashback | Done | All 5 correspond to rows in sample_queries.csv, 20/20 overall |
| 17. Guardrails | No invented rates/partners/exclusions, mention effective date, verify-with-issuer, confirm before transfer | Done | Effective date now populated, threaded through, and cited live; qualitative hallucination check added |
| 18. Demo Flow | Ingestion -> simple query -> multi-turn -> transfer -> monitoring | Fully walkable | Every step live-verified across three UIs (Streamlit, curl, Next.js) |
| 19. Final Deliverables | App, DB, ingestion, LangGraph, tools, approval, guardrails, monitoring, eval, report, video, GitHub | Mostly done | Written project report produced (`Final_Project_Report.docx`); demo video and GitHub push are user actions by explicit user choice |

## Bugs found and fixed across both verification passes

**First pass** (10 fixes): guardrail false-positives on transfer/monthly answers,
monitoring confidence-regex failure, Test Case 4 (rent, no amount) misrouted to
clarification instead of answering directly, guardrail over-flagging genuine
"insufficient information" refusals, guardrail missing RAG-citation numbers as
grounded evidence, a crash from a bare-comma regex match, effective_date/
source_url never populated due to a run-order bug, evaluation harness stale
relative to Stage 2/3 architecture, `tools/rule_validator.py` missing entirely.

**Second pass** (this round), addressing the four items the user explicitly
asked to be fixed:

1. **Clarification and Comparison nodes were inlined, not separate graph
   nodes.** Fixed: `clarify_missing_info_node` is now a genuine
   `interrupt()`-based node that asks a real follow-up question, folds the
   answer into the query, and loops back through `classify_intent` for
   re-classification (giving up gracefully after one attempt) — a materially
   better user experience than the old canned-refusal approach, not just a
   structural relabeling. `compare_cards_node` is now a genuine standalone
   node: `calculate_single_node`/`calculate_monthly_node` were stripped down
   to pure calculation, and all cross-card ranking/best-card selection moved
   into `compare_cards_node`, which runs for single-transaction, monthly, and
   transfer intents alike.
2. **`source_document_id` vs. spec's literal `source_chunk_id` naming.**
   Fixed: added `source_chunk_id` (FK to `document_chunks.chunk_id`) to both
   `reward_rules` and `transfer_partners`, alongside the existing
   `source_document_id`. Backfilled via `database/backfill_source_chunks.py`
   (best-effort keyword matching against ingested chunks) — 39/40 reward_rules
   and 11/11 transfer_partners matched; the one miss is a genuine PDF
   chunk-boundary artifact (the word "dining" for SBI Cashback falls between
   two chunks), not a logic defect.
3. **Guardrail only caught numeric hallucinations, not qualitative ones.**
   Fixed: added `check_qualitative_claims()`, a second-pass LLM-judge check
   that compares the answer's non-numeric claims against retrieved evidence.
   Verified live: passes a grounded answer cleanly, and correctly flags an
   answer inventing "free airport lounge access" and a "complimentary golf
   membership" not present in any retrieved data — a class of hallucination
   the numeric-only check could never catch.
4. **Hybrid retrieval, RAGAS, live LangSmith/Phoenix, demo video, report,
   GitHub push.**
   - Hybrid retrieval: implemented (see Section 7 row above), with a measured
     improvement on a previously-failing query.
   - RAGAS: implemented and verified live, after resolving two genuine
     upstream compatibility issues (see below).
   - LangSmith: live-verified with a real API key — confirmed via the
     LangSmith API that a query produces a full trace tree.
   - Phoenix: attempted live installation; found a genuine, documented
     upstream blocker (not worked around with a hack — see below).
   - Demo video: not produced, by explicit user choice this session.
   - Final written report: produced (`Final_Project_Report.docx`).
   - GitHub push: skipped, by explicit user choice this session.

### RAGAS integration details

`ragas` 0.4.3 installs cleanly on Python 3.14, but two real compatibility
issues surfaced during live testing:

- `ragas.llms.base` imports `langchain_community.chat_models.vertexai`, which
  was removed in the latest `langchain-community` (0.4.2) — an upstream
  incompatibility between ragas's own dependency and its pinned range. Fixed
  by pinning `langchain-community==0.3.31` (see `requirements-optional.txt`).
- `ResponseRelevancy`'s default `strictness=3` requests multiple LLM
  candidates per call (`n>1` sampling), which the Gemini Developer API
  rejects ("Multiple candidates is not enabled for this model"). Fixed with
  `strictness=1`.

With both fixes, all three metrics compute correctly using
`LangchainLLMWrapper`/`LangchainEmbeddingsWrapper` (deprecated in ragas 0.4.x
but still functional) wrapping the same `ChatGoogleGenerativeAI` /
`GoogleGenerativeAIEmbeddings` instances the agent itself uses. Verified
sample scores from live runs: Faithfulness 0.333, Answer Relevancy 0.697,
Context Precision ~1.0.

### Phoenix environment limitation (documented, not worked around)

Live installation of `arize-phoenix` on this Python 3.14 / Windows environment
fails: one of its transitive dependencies (`sqlean-py`, needed for Phoenix's
local SQLite trace store) has no prebuilt wheel for Python 3.14 yet (confirmed
by checking PyPI directly — a `cp312-win_amd64` wheel exists, no `cp314`
wheel), forcing a source build that fails with a missing header file in the
sdist itself (an upstream packaging bug, not something fixable from this
codebase). No other Python version was available on this machine to work
around it. `monitoring/phoenix_config.py` was hardened to catch this failure
mode (and any other broken/partial install) and fail soft rather than crash
the app — documented plainly in the module docstring rather than silently
hidden or faked as working.

## Test status (all re-run fresh at the end of this pass)

- `pytest tests/` -> 59/59 passed (calculator, retrieval, hybrid retrieval,
  Stage 2 orchestration/interrupts incl. new Clarification/Comparison node
  tests, guardrails incl. qualitative-claim regression tests, monitoring,
  rule validator, source_chunk_id backfill, live-LLM agent outputs)
- `evaluation/rag_eval.py` -> real Precision@5/Recall@5/MRR, improved by
  hybrid retrieval (see table in Section 7 row above)
- `evaluation/calculation_eval.py` -> 20/20 on all 5 metrics
- `evaluation/hallucination_eval.py` -> 3/3 PASS
- `evaluation/ragas_eval.py` -> real Faithfulness/Answer Relevancy/Context
  Precision scores computed and verified live

## Remaining honest gaps

- Hybrid retrieval uses on-the-fly `to_tsvector()` rather than a materialized,
  indexed tsvector column — fine at this corpus size, would need a GIN index
  at larger scale.
- RAGAS integration relies on ragas's deprecated wrapper API (functional in
  0.4.3, slated for removal in a future major version).
- Phoenix cannot be live-tested in this specific environment (Python 3.14 on
  Windows) — a documented upstream packaging gap, not a code defect.
- Demo video, and pushing this repository to GitHub, are user actions —
  explicitly deferred by user choice this session, not omissions.
