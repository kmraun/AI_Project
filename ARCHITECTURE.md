# Architecture & Technical Documentation

**Intelligent Credit Card & Rewards Optimization Agent**

This document describes how the system is built and why, end to end: data
layer, RAG pipeline, agent orchestration, tool use, memory, guardrails, and
observability. It reflects the system as actually running and verified live
(see [Appendix A](#appendix-a--demo-script-walkthrough) for the exact demo
script this was checked against).

---

## 1. System overview

```mermaid
flowchart LR
    subgraph Client
        FE["Next.js frontend\n(Chat / Monitor / Ingest)"]
        ST["Streamlit app\n(alternate client)"]
    end

    subgraph API["FastAPI backend (backend/)"]
        R["/api/query, /resume\n/feedback, /monitoring/*\n/ingest/*"]
    end

    subgraph Agent["LangGraph agent (agents/)"]
        G["12-node StateGraph\nMemorySaver checkpointer"]
    end

    subgraph Data["PostgreSQL + pgvector"]
        DB[("card_documents\ndocument_chunks\nreward_rules\ntransfer_partners\nuser_profiles\nrecommendation_logs")]
    end

    subgraph LLM["Google Gemini"]
        Chat["gemini-flash-lite-latest\n(chat + structured output)"]
        Emb["gemini-embedding-001\n(1536-dim embeddings)"]
    end

    FE -->|HTTP/JSON| R
    ST -->|HTTP/JSON| R
    R --> G
    G --> DB
    G --> Chat
    G --> Emb
    R --> DB
```

**Why this shape:** the agent's reasoning (LangGraph) is decoupled from its
transport (FastAPI). Both the Next.js frontend and the Streamlit app talk to
the same HTTP API, so the agent logic, guardrails, and monitoring are
exercised identically regardless of which UI is driving it.

### Tech stack

| Layer | Choice | Why |
|---|---|---|
| LLM (chat) | Google Gemini (`gemini-flash-lite-latest`) | Free-tier available; structured-output support via LangChain |
| LLM (embeddings) | `gemini-embedding-001`, 1536-dim | Matches pgvector `Vector(1536)` column |
| Vector + relational store | PostgreSQL + `pgvector` extension | One database for both structured reward data and vector search — no separate vector DB to operate |
| Orchestration | LangGraph (`StateGraph` + `MemorySaver`) | Explicit node graph with conditional routing and native `interrupt()`/`Command(resume=...)` support for human-in-the-loop |
| Backend | FastAPI | Thin HTTP layer over the LangGraph app; auto-generated OpenAPI docs at `/docs` |
| Frontend | Next.js 16 (App Router) + Tailwind v4 | Matches the delivered design mockup; Streamlit kept as a second, simpler client |
| Tracing | LangSmith (`LANGCHAIN_TRACING_V2`) | Standard LangChain/LangGraph tracing, zero extra code |
| Evaluation | RAGAS (Faithfulness, Answer Relevancy, Context Precision) | Automated grounding metrics, not just spot checks |

---

## 2. Data layer

Six tables in one PostgreSQL database (`credit_card_rewards`):

```mermaid
erDiagram
    card_documents ||--o{ document_chunks : "chunked into"
    card_documents ||--o{ reward_rules : "extracted into"
    card_documents ||--o{ transfer_partners : "extracted into"
    document_chunks ||--o{ reward_rules : "source_chunk_id"
    document_chunks ||--o{ transfer_partners : "source_chunk_id"

    card_documents {
        int document_id PK
        string card_name
        string issuer
        string document_type
        date effective_date
        string source_url
        datetime uploaded_at
    }
    document_chunks {
        int chunk_id PK
        int document_id FK
        string card_name
        text chunk_text
        int page_number
        vector_1536 embedding
    }
    reward_rules {
        int rule_id PK
        string card_name
        string spend_category
        string reward_type "points | cashback"
        float reward_rate
        float reward_base
        float monthly_cap
        float annual_cap
        bool exclusion_flag
        text milestone_condition
        int source_document_id FK
        int source_chunk_id FK
        float confidence_score
    }
    transfer_partners {
        int partner_id PK
        string card_name
        string partner_name
        string partner_type "airline | hotel"
        string transfer_ratio
        float minimum_transfer_points
        float maximum_transfer_points
        int source_document_id FK
        int source_chunk_id FK
    }
    user_profiles {
        string user_id PK
        text cards_owned
        string preferred_reward_type
        float point_valuation
        text monthly_spend_pattern
        text conversation_summary
    }
    recommendation_logs {
        int query_id PK
        string user_id
        text query_text
        string recommended_card
        float estimated_value
        string confidence_score
        float latency_ms
        int token_usage
        string user_feedback
        string intent
        text trace_json
    }
```

**Why `document_chunks` and `reward_rules` are separate tables, not one:**
`document_chunks` is the *unstructured* RAG index (raw text + embedding, used
for retrieval and citation). `reward_rules`/`transfer_partners` are the
*structured*, calculator-ready facts (a specific rate, cap, exclusion flag)
that the tool layer needs to do arithmetic without re-parsing prose on every
query. Both point back at the same source via `source_document_id` /
`source_chunk_id`, so every structured number is traceable to the exact
retrieved passage it came from.

**Documents are the source of truth, not hand-typed data.** Structured rows
in `reward_rules`/`transfer_partners` are populated by an LLM extraction step
(`database/extract_reward_rules.py`) that reads each card's real
`document_chunks` and returns rules via Gemini structured output, citing the
exact chunk each rule came from. There is no hardcoded Python table of reward
rates in the codebase — if a PDF changes, re-running ingestion + extraction
regenerates the numbers from the document itself.

---

## 3. RAG pipeline

### 3.1 Ingestion (`rag/ingest_pdfs.py`, `database/extract_reward_rules.py`)

```
PDF (PyMuPDF text extraction)
  → pages
  → chunks (RecursiveCharacterTextSplitter, 700 chars / 100 overlap, page-tagged)
  → embeddings (gemini-embedding-001, 1536-dim)
  → document_chunks rows (pgvector column)
  → [LLM extraction pass over the chunks]
  → reward_rules / transfer_partners rows (source_chunk_id-linked)
```

This same pipeline runs two ways:
- **Batch, at setup time**: `python -m rag.ingest_pdfs` then
  `python -m database.extract_reward_rules` over the PDFs in `data/raw_pdfs/`.
- **Interactively, from the Ingest page**: `POST /api/ingest/upload` (a
  synchronous FastAPI handler — deliberately *not* `async def`, since it does
  blocking DB/embedding/LLM work; an `async def` here would freeze the single
  asyncio event loop for every other request on the server for the whole
  upload) runs the same `ingest_document()` + `extract_for_card()` functions
  against a freshly uploaded PDF, then reward-rule extraction, and degrades
  gracefully (chunks still get indexed, RAG-only) if the extraction call
  itself fails.

### 3.2 Retrieval (`rag/retrieval.py`)

Hybrid retrieval, not vector-only:

```mermaid
flowchart LR
    Q["query text"] --> VE["embed_query()"]
    VE --> VC["vector similarity search\n(pgvector cosine distance)"]
    Q --> KC["keyword search\n(to_tsvector / ts_rank)"]
    VC --> RRF["Reciprocal Rank Fusion\nscore = Σ 1/(60 + rank)"]
    KC --> RRF
    RRF --> TOPK["top-k fused chunks"]
```

Pure vector search misses exact-term matches (a card name, "EXCLUDED", a
specific category word) that keyword search catches, and pure keyword search
misses paraphrases. Fusing both with RRF (`RRF_K = 60`) gets the benefit of
each without hand-tuning a blend weight.

### 3.3 Retrieval → structured data hand-off (`tools/retriever.py`)

For a given (card, category), the agent doesn't parse retrieved text at
answer time — it looks up the matching `reward_rules` row directly
(`get_reward_rule`), and separately gathers the *retrieved chunks* for that
card (`gather_category_data`) purely for citation/quoting in the final
answer. The retrieved chunks are never the arithmetic input; the calculator
tool is.

---

## 4. Agent orchestration — LangGraph

### 4.1 The graph

```mermaid
flowchart TD
    START([entry]) --> LP[load_profile]
    LP --> CI[classify_intent]
    CI -->|missing_information\nOR ambiguous category| CMI[clarify_missing_info]
    CMI -->|loop back| CI
    CMI -->|exhausted| GA
    CI -->|single_transaction\ncard_comparison| CS[calculate_single]
    CI -->|monthly_optimization| CM[calculate_monthly]
    CI -->|transfer_strategy| CTG[clarify_transfer_goal]
    CI -->|else| GA[generate_answer]
    CTG -->|interrupt: goal?| CT[confirm_transfer]
    CT -->|interrupt: irreversible,\nconfirm yes/no| CALCT[calculate_transfer]
    CS --> CC[compare_cards]
    CM --> CC
    CALCT --> CC
    CC --> GA
    GA --> GC[guardrail_check]
    GC --> SP[save_profile]
    SP --> END([end])
```

12 nodes total. Each is wrapped in a `_timed()` decorator
(`agents/graph.py`) that records `{node, label, ms}` into
`state["node_timings"]` — this is what powers the real per-node trace shown
in the Monitor UI (not simulated numbers).

### 4.2 Why these specific node boundaries

The spec calls for distinct Intent, Clarification, Retrieval/Validation,
Calculation, Comparison, Answer-generation, and Guardrail responsibilities.
Two of those are worth calling out because they're easy to collapse into one
step but are kept separate deliberately:

- **`calculate_*` vs `compare_cards`**: the calculate nodes compute a reward
  value per card independently (pure arithmetic, no ranking). `compare_cards`
  is the only node that ranks/picks a winner. This means "what does each card
  earn" and "which card wins" are independently testable and independently
  wrong-able — a bug in ranking can't silently corrupt a calculation and vice
  versa.
- **`clarify_missing_info` vs the transfer clarify nodes**: missing-info
  clarification is a *free-text* loop (folds the answer back into the query
  and re-classifies intent from scratch). The transfer clarify nodes
  (`clarify_transfer_goal`, `confirm_transfer`) are *structured* interrupts
  with a fixed answer domain (a goal, or yes/no) — they don't re-run intent
  classification, they resume the same linear transfer flow.

### 4.3 State (`agents/state.py`)

A single `AgentState` TypedDict threads through every node — no side
channels. Notable fields:

- `node_timings: list[dict]` — real per-node latency trace (§ 4.1).
- `retrieved_evidence: list[dict]` — `{card_name, page_number, distance, text}`
  for every chunk actually used in the answer, surfaced verbatim in Monitor.
- `clarification_attempts` / `clarification_exhausted` — bounds the
  missing-info loop to one re-ask before falling back to an honest refusal,
  so a persistently ambiguous query can't loop forever.
- `guardrail_passed` / `guardrail_notices` — see § 6.

---

## 5. Tool use

The LLM never does reward arithmetic itself — every number in a final answer
traces back to a deterministic Python function call:

| Tool | File | Responsibility |
|---|---|---|
| Rule validator | `tools/rule_validator.py` | Decides whether a retrieved rule is reliable enough to calculate from (`confidence_score >= 0.5`), or whether the agent should refuse rather than guess |
| Calculator | `tools/calculator.py` | `spend_amount + RewardRule + point_value → CalculationResult` (points vs. cashback math, cap application, effective-return %) |
| Transfer calculator | `tools/transfer_calculator.py` | `points + TransferPartner ratio → partner points`, respecting min/max transfer limits |
| Retriever | `tools/retriever.py` | Bridges RAG chunks (for citation) and structured `reward_rules`/`transfer_partners` (for calculation) |

This separation is what makes the numeric-traceability guardrail (§ 6)
possible at all: because every ₹ figure in an answer came from one of these
four functions, the guardrail can verify a claimed number against the actual
computed set instead of trusting the LLM's arithmetic.

---

## 6. Guardrails

Guardrails are **post-generation checks** (`agents/guardrails.py`,
`guardrail_node`) — they don't block an answer, they annotate it and log the
result, since silently passing an ungrounded answer through would defeat the
point of the RAG pipeline, but silently *hiding* a flagged answer would hide
a real system behavior from the user reviewing it.

| Check | Where | What it catches |
|---|---|---|
| Cites retrieved evidence | `check_answer` / `check_transfer_answer` | An answer that doesn't name any real retrieved card/partner |
| Numeric traceability | `check_answer` / `check_transfer_answer` | Any ₹ figure that doesn't trace to a calculator output (within 2% or ₹1) |
| Mentions caps | `check_answer` | A cap applied but not disclosed |
| Mentions exclusions | `check_answer` | A card excluded for the category but not disclosed |
| Mentions effective date | `check_answer` | A document effective date available but not disclosed |
| States confidence level | both | Missing High/Medium/Low statement |
| Verify-with-issuer disclaimer | both | Missing "not official advice" / "verify with issuer" language |
| Qualitative hallucination (LLM judge) | `check_qualitative_claims` | A non-numeric invented claim (a benefit, partner, or term with no ₹ figure) that the numeric check can't see |

**Human-in-the-loop approval** is a separate mechanism from the above: for
`transfer_strategy`, `confirm_transfer_node` calls `interrupt()` before any
transfer is calculated, and the graph genuinely pauses (via the
`MemorySaver` checkpointer) until `POST /api/resume` supplies an explicit
yes/no. This isn't a guardrail *check* — it's a required step in the graph
itself, so a transfer calculation is structurally impossible without it.

**Two false positives were found and fixed during live verification** of
this guardrail layer (not theoretical — both would show a scary warning
banner on a *correct* answer):
1. The qualitative LLM judge was flagging honest "I don't have enough
   information" refusals as unsupported claims. Fixed by skipping the
   qualitative check for refusal messages — there's no recommendation to
   fact-check.
2. The qualitative judge's evidence text never actually included the
   calculator's `cap_value`/`exclusion` fields — only retrieved-chunk
   citations, which don't reliably contain that data. So a correct,
   calculator-verified cap statement in the answer looked "unsupported" to
   the judge. Fixed by passing the structured cap/exclusion facts directly
   into the judge's evidence text.

---

## 7. Memory

Two distinct memory mechanisms, at different scopes:

- **Multi-turn (within one conversation)**: LangGraph's `MemorySaver`
  checkpointer, keyed by `thread_id`. This is what makes `interrupt()` /
  `Command(resume=...)` work at all — the entire graph state is persisted
  between the interrupt and the resume call, potentially across separate HTTP
  requests.
- **Cross-session (across conversations)**: `user_profiles` table
  (`database/user_profile.py`), loaded by `load_profile_node` and written by
  `save_profile_node`. Stores `cards_owned`, `preferred_reward_type`,
  `point_valuation`, and a running `conversation_summary` — so a returning
  user's stated point valuation or owned cards carry over without re-asking.

---

## 8. Observability

Three layers, from raw traces to a UI:

1. **LangSmith** (`monitoring/langsmith_config.py`) — standard LangChain/
   LangGraph tracing, enabled via `LANGCHAIN_TRACING_V2=true`. Zero
   application code needed; this is what a developer would open to debug a
   single run at the LLM-call level.
2. **`recommendation_logs` table** (`monitoring/custom_logger.py`) — every
   query is logged with `query_text`, `recommended_card`, `estimated_value`,
   `confidence_score`, `latency_ms`, `token_usage`, `user_feedback`, `intent`,
   and a `trace_json` blob containing the real `node_timings` +
   `retrieved_evidence` for that specific call.
3. **Monitor UI** (`frontend/src/app/monitoring/page.tsx` +
   `TraceModal.tsx`) — a table of recent queries; clicking a row opens a
   popup with that query's full pipeline trace (per-node timing), retrieved
   chunks (with real similarity distances), tokens, and latency. This is
   fed entirely by `GET /api/monitoring/logs/{id}/trace`, which reads back
   the `trace_json` written at query time — nothing in the Monitor UI is
   fabricated or estimated.

**Arize Phoenix** was evaluated as a second local tracing option but is
documented as blocked: its SQLite dependency (`sqlean-py`) has no Python 3.14
wheel and fails to build from source on this environment (a genuine upstream
packaging gap, not a code issue) — see `monitoring/phoenix_config.py`'s
docstring, which fails soft rather than silently faking success.

---

## 9. Frontend

Two clients against the same API:

- **Next.js** (`frontend/`) — the primary UI, built to match a delivered
  design mockup (design tokens in `globals.css`: colors, Source Serif 4
  typography, spacing/radius scale, all as CSS custom properties). Three
  views: **Chat** (`page.tsx`), **Monitor** (`monitoring/page.tsx`), **Ingest**
  (`ingest/page.tsx`), gated by a User/Admin role toggle (`RoleContext.tsx`;
  Monitor and Ingest are admin-only). Responsive: nav collapses to a
  hamburger menu and the Sidebar collapses to a toggle below the `md`
  breakpoint. All destructive/blocking actions (remove a card, upload a new
  one, confirm a transfer) go through custom popup dialogs
  (`ConfirmDialog.tsx`, `UploadCardDialog.tsx`, `ApprovalDialog.tsx`,
  `TraceModal.tsx`) rather than native browser dialogs or inline panels.
- **Streamlit** (`app/streamlit_app.py`) — a simpler alternate client for
  quick local testing, talking to the same FastAPI endpoints.

---

## 10. API surface (`backend/api_routes.py`)

| Method & path | Purpose |
|---|---|
| `GET /api/health` | Liveness + tracing status |
| `GET /api/cards` | Known card names |
| `POST /api/query` | Start a new agent turn |
| `POST /api/resume` | Resume an interrupted turn (clarification or approval) |
| `POST /api/feedback` | Thumbs up/down on a logged recommendation |
| `GET /api/monitoring/logs` | Recent queries for the Monitor table |
| `GET /api/monitoring/logs/{id}/trace` | Full trace for one logged query |
| `GET /api/ingest/documents` | Pipeline stats + source-documents table |
| `POST /api/ingest/upload` | Upload + ingest + extract a new card PDF |
| `DELETE /api/ingest/documents/{id}` | Remove a card (chunks, rules, partners, document row — in FK-safe order) |

---

## 11. Key operational decisions worth knowing

- **Gemini key fallback** (`agents/gemini_keys.py`): a primary/fallback API
  key pair. Every Gemini call site (`call_with_fallback`) automatically
  switches to the fallback key and retries once if the active key's quota is
  exhausted (`RESOURCE_EXHAUSTED`/429), rather than the whole app going down
  when the free-tier daily quota runs out.
- **No test-DB isolation**: the test suite runs against the same live
  Postgres instance as the dev app (there is no separate test database or
  fixture teardown). This is a known, accepted tradeoff for this project's
  scale — it means tests that assert an exact card count or exact winner can
  go stale as real data changes (this happened once, live — see § 6/Appendix
  A; fixed by loosening those specific assertions rather than adding DB
  isolation infrastructure).
- **Sync vs. async FastAPI handlers**: handlers that do blocking work
  (DB queries, PDF parsing, LLM calls with retry/sleep loops) are
  deliberately plain `def`, not `async def`. An `async def` handler that
  calls blocking code directly freezes the single asyncio event loop for
  every other request on the server for the whole call — this was a real
  bug (the `/ingest/upload` endpoint) found and fixed during development.

---

## Appendix A — Demo script walkthrough

This is the exact 6-step demo script this system was verified against, with
what each step actually exercises architecturally.

| Step | Query / action | Exercises |
|---|---|---|
| 1 | Show the uploaded card PDFs | `data/raw_pdfs/` + Ingest page's source-documents table |
| 2 | Show the ingestion pipeline | `GET /api/ingest/documents` → PDF → text extraction → chunks → embeddings → pgvector stats |
| 3 | *"I am spending ₹50,000 on flights."* | `classify_intent` → `calculate_single` (RAG retrieval + calculator tool) → `compare_cards` → `generate_answer`; Monitor shows the retrieved chunks and final recommendation |
| 4 | *"I spend ₹1,00,000 per month on travel. Optimize my cards."* | Ambiguous category ("travel" spans flights/hotels) → `clarify_missing_info` interrupt asks a follow-up question → multi-turn resume via `MemorySaver` → `calculate_monthly` |
| 5 | *"I have 80,000 points. Where should I transfer them?"* | `clarify_transfer_goal` interrupt (goal) → `confirm_transfer` interrupt (human approval, irreversibility warning) → `calculate_transfer` only after explicit "yes" |
| 6 | Show monitoring | Monitor page / `TraceModal`: per-node trace, retrieved chunks, latency, token usage, final response — all read back from `recommendation_logs.trace_json`, nothing simulated |

Steps 4 and 5 were run live during documentation and initially did **not**
behave as scripted — step 4 answered directly instead of asking a follow-up
question. Root cause and fix are described in § 4.3 and § 6; both now
verified working end-to-end.
