# Intelligent Credit Card & Rewards Optimization Agent

An AI agent that recommends the best credit card / reward strategy for a transaction by
retrieving card terms from a vector database (RAG), calculating reward value with a tool,
and giving a grounded, explainable recommendation.

See also: `Final_Project_Report.docx` (full written report), `VERIFICATION.md`
(spec-to-implementation mapping with evidence), and `FEATURE_CHECKLIST.md`
(item-level checklist of every spec feature).

## Stage 1: RAG + Single Agent MVP

Given a spend description (e.g. "I am spending ₹50,000 on flights"), the agent:

1. Retrieves relevant reward rules for each known card from PostgreSQL/pgvector.
2. Calls a calculator tool to compute reward value per card.
3. Recommends the best card with a grounded, explainable answer (rule cited, assumptions,
   caps/exclusions, confidence level).

## Stage 2 (current): Orchestration, Memory, and Tool Use

The agent is now a multi-node LangGraph workflow (`agents/graph.py`) with:

- **Intent classification** into `single_transaction`, `monthly_optimization`,
  `transfer_strategy`, `card_comparison`, or `missing_information`.
- **Monthly spend optimization** (spec Use Case 2): parses several category+amount
  pairs from one message and recommends a card per category.
- **Point transfer strategy** (spec Use Case 3): retrieves `transfer_partners`,
  asks the user's redemption goal via a LangGraph `interrupt()` if not stated,
  computes partner-point conversions with `tools/transfer_calculator.py`, and
  requires explicit human confirmation before finalizing a transfer route.
- **User memory** (`database/user_profile.py` / `user_profiles` table): stores
  cards owned, preferred reward type, point valuation, and monthly spend pattern
  across turns.
- **Human-in-the-loop**: implemented with LangGraph's `interrupt()` +
  `Command(resume=...)` and a `MemorySaver` checkpointer keyed by a per-conversation
  `thread_id`, so the graph can pause mid-run for a clarifying question and resume
  exactly where it left off.

The Streamlit app (`app/streamlit_app.py`) is now a chat interface that transparently
handles these pauses — when the agent asks a follow-up question, your next message
answers it and the graph resumes.

## Stage 3 (current): Guardrails and Monitoring

- **Guardrail node** (`agents/guardrails.py`, wired in as `guardrail_check` in the
  graph): checks that the answer cites a retrieved card, mentions caps/exclusions
  when they apply, states a confidence level, includes an issuer-verification
  disclaimer, and that every Rs. figure claimed traces back to calculator output
  (not invented). Failures don't block the answer — they're appended as a visible
  "⚠️ Guardrail notice" and logged.
- **Monitoring** (`monitoring/custom_logger.py`): every completed run is written to
  `recommendation_logs` — query, retrieved citations, recommended card, estimated
  value, confidence, latency, token usage. The Streamlit "📊 Monitoring Dashboard"
  tab shows the recent log table plus average latency and 👍/👎 feedback counts.
- **Feedback collection**: thumbs up/down buttons under each answer in the chat UI,
  persisted to `recommendation_logs.user_feedback`.
- **Tracing** (`monitoring/langsmith_config.py`, `monitoring/phoenix_config.py`):
  LangSmith is opt-in via `.env` (`LANGCHAIN_TRACING_V2=true` + `LANGCHAIN_API_KEY`) —
  live-verified: real traces (per-node execution incl. the underlying LLM call)
  confirmed via the LangSmith API after a live query. Phoenix is an optional
  local alternative; see `requirements-optional.txt` for a known Python 3.14
  packaging limitation (works on 3.12/3.13).

## Evaluation

- `evaluation/rag_eval.py` — retrieval quality: Precision@K, Recall@K, MRR,
  context relevance, against a labeled query set.
- `evaluation/calculation_eval.py` — runs the full 20-query dataset through the
  live agent, checking category/amount extraction, clarification behavior,
  exclusion mentions, and cap mentions against `golden_answers.csv`.
- `evaluation/hallucination_eval.py` — heuristic check that every Rs. figure in
  an answer traces back to calculator output or retrieved evidence.
- `evaluation/ragas_eval.py` — real RAGAS metrics (Faithfulness, Answer
  Relevancy, Context Precision) computed by the same Gemini models used by the
  agent, judging its own answers. Requires the optional dependencies in
  `requirements-optional.txt` (`pip install -r requirements-optional.txt`).

## Frontend: Next.js

`frontend/` is a Next.js (App Router, TypeScript, Tailwind) UI — the spec's "Optional
later: Next.js frontend" — that is a pure HTTP client of the FastAPI backend (no direct
Python imports). It has two pages:

- `/` — the chat UI: same conversation flow as the Streamlit app (query → grounded
  answer, or a clarification/confirmation question that pauses the conversation until
  answered), plus 👍/👎 feedback buttons and a "show raw calculation data" expander.
- `/monitoring` — the monitoring dashboard: recent `recommendation_logs` rows plus
  average latency and feedback counts.

Run it with:

```bash
cd frontend
npm install
npm run dev
```

It reads the backend URL from `NEXT_PUBLIC_API_BASE_URL` (`frontend/.env.local`,
defaults to `http://localhost:8000/api`). The Streamlit app and this Next.js app are
two independent frontends for the same backend — use whichever you prefer, or both.

## Backend: FastAPI

The LangGraph agent runs behind a FastAPI service (`backend/main.py`, `backend/api_routes.py`)
rather than being called in-process — matching the spec's tech stack. Endpoints:

- `POST /api/query` — `{query, point_value_inr, user_id, thread_id?}` → runs the agent;
  response includes either `awaiting_clarification` + `clarification_question`, or the
  final grounded answer plus calculation/guardrail/monitoring data.
- `POST /api/resume` — `{thread_id, answer}` → resumes a paused (interrupted) run.
- `POST /api/feedback` — `{query_id, feedback}` → records thumbs up/down.
- `GET /api/cards` — list of known card names.
- `GET /api/monitoring/logs` — recent `recommendation_logs` rows.
- `GET /api/health` — health check + tracing status.

Interactive API docs are auto-generated at `http://localhost:8000/docs` once the backend
is running. The Streamlit app (`app/streamlit_app.py`) is a pure HTTP client of this API —
set `API_BASE_URL` in the environment to point it elsewhere (defaults to
`http://localhost:8000/api`).

## Final Capstone Deliverables Checklist (spec Section 19)

- [x] Working Streamlit app (chat + monitoring dashboard)
- [x] Working Next.js app (chat + monitoring dashboard, `frontend/`)
- [x] FastAPI backend (`backend/main.py`, `backend/api_routes.py`)
- [x] PostgreSQL vector database (pgvector, HNSW index)
- [x] PDF ingestion pipeline
- [x] LangGraph agent workflow (intent routing, memory, human-in-the-loop)
- [x] Calculator tool + transfer calculator tool
- [x] Card recommendation logic (single transaction, monthly optimization, comparison)
- [x] Human approval flow (transfer goal clarification + explicit confirmation)
- [x] Guardrail checks
- [x] Monitoring dashboard (recommendation_logs + Streamlit tab)
- [x] Evaluation dataset (`data/sample_queries.csv`, `data/golden_answers.csv`,
      `data/sample_queries_stage2.csv`, `evaluation/*.py`, incl. real RAGAS
      metrics in `evaluation/ragas_eval.py` — see `requirements-optional.txt`)
- [ ] Final project report / demo video (not generated by this session — see below)
- [ ] GitHub repository with README (README is complete; pushing to GitHub is a
      user action, not performed automatically)

## Setup

1. Create a virtualenv and install dependencies:

   ```bash
   python -m venv venv
   source venv/Scripts/activate   # Windows Git Bash
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill in `GOOGLE_API_KEY` and `DATABASE_URL`.
   (This project uses Google Gemini for both chat and embeddings — `gemini-flash-latest`
   for reasoning and `gemini-embedding-001` for RAG embeddings.)

3. Create the database and enable pgvector (already done for this project):

   ```sql
   CREATE DATABASE credit_card_rewards;
   CREATE EXTENSION IF NOT EXISTS vector;
   ```

4. Initialize tables:

   ```bash
   python -m database.db
   ```

5. Ingest the sample card PDFs, then extract structured reward rules and
   transfer partners directly from the ingested chunks (documents are the
   source of truth — nothing here is hand-typed):

   ```bash
   python -m rag.ingest_pdfs
   python -m database.extract_reward_rules
   ```

6. Run the FastAPI backend (in one terminal):

   ```bash
   uvicorn backend.main:app --reload --port 8000
   ```

7. Run the Streamlit app (in another terminal):

   ```bash
   streamlit run app/streamlit_app.py
   ```

## Folder Structure

See project spec (`Capstone Project- Intelligent Credit Card & Rewards Optimization Agent.pdf`)
for the full staged plan (Stage 1 MVP → Stage 2 memory/orchestration → Stage 3 guardrails/monitoring).

```
credit-card-rewards-agent/
  app/               Streamlit UI (HTTP client of the backend)
  frontend/          Next.js UI (HTTP client of the backend) — App Router, TypeScript, Tailwind
  backend/           FastAPI app (main.py, api_routes.py) wrapping the LangGraph agent
  agents/            LangGraph agent, state, prompts
  tools/             calculator, retriever tools
  rag/               PDF ingestion, chunking, embedding, retrieval
  database/          SQLAlchemy models, db session, schema.sql, seed data
  data/              raw_pdfs, processed_chunks, sample_queries.csv, golden_answers.csv
  evaluation/        retrieval / calculation / hallucination eval scripts
  monitoring/        tracing & logging (custom_logger, langsmith_config, phoenix_config)
  tests/             unit tests
```

## Cards Covered (Stage 1, synthetic sample data)

- Axis Bank Atlas
- HDFC Diners Club Black
- HDFC Infinia
- American Express Platinum Travel
- SBI Cashback

> Card terms in `data/raw_pdfs/` are **synthetic sample documents** created for development
> and testing. They are representative of real reward structures but should be replaced with
> actual issuer T&Cs before any real financial use.
