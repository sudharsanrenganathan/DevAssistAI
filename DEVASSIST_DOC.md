# DevAssist AI — Master Project Document

> **Purpose.** Single source of truth for the DevAssist AI platform: what it is, how every
> part works today, and how it is deployed — written to be the factual basis for an IEEE
> conference paper.
> **Maintained by:** Sayan Siddarth.
> **Last verified against the codebase:** 2026-08-22 (branch `main`, commit `22aeeb4`).
> **Verification method:** every claim below was read from source in this repository, not from
> older design notes. Where earlier docs disagree with the code, the code wins — see
> §14 *Supervisor's Findings* for the specific corrections.

---

## 0. One-line and one-paragraph descriptions (use these verbatim)

**Elevator pitch (one line).**
DevAssist AI is a unified, multi-tenant web platform that puts six AI-assisted developer tools —
general chat, document Q&A (RAG), code analysis, an online judge, an online compiler, an AI
project builder, plus a visual explainer and a fully-offline mode — behind one login, one
LLM token-budget governor, and one three-service deployment, running entirely on free-tier cloud
infrastructure.

**Abstract-ready paragraph (one short).**
DevAssist AI is a full-stack, production-deployed AI developer-assistance platform that unifies
several independent tools behind a single authenticated web application: a general-purpose
programming chat assistant, a document-grounded question-answering assistant using
retrieval-augmented generation (RAG), an AI code analyzer, a competitive-programming online judge,
a multi-language online compiler, an AI project builder that turns a natural-language prompt into a
complete multi-file web project, a "Circuit" visual step-by-step explainer, and an "Offline Studio"
that runs entirely on the user's machine through a local model. The system is built as three
independently deployed services — a framework-free HTML/JS/CSS frontend on Vercel, a Spring Boot 3
(Java 21) gateway on Render, and a FastAPI (Python 3.11) AI engine on Render — coordinated over
Supabase (PostgreSQL with the `pgvector` extension, Supabase Auth for JWT identity, and Supabase
Storage). Its two distinctive engineering contributions are (1) a two-phase, fail-open,
database-atomic **token-governance layer** that lets many users safely share one free-tier LLM API
key through a per-user hard quota drawn from a shared daily pool, and (2) an **embedding-free-on-the-
server semantic RAG pipeline** that offloads embedding generation to a Supabase edge function and
stores/searches 384-dimensional vectors in `pgvector`, giving true semantic document retrieval
inside a 512 MB memory envelope. This retrieval design is itself the outcome of a documented
four-stage evolution — FAISS+embedding vector search (rejected for build timeouts and out-of-memory
kills on the free tier), naive full-text prompt-stuffing (rejected for losing long documents and
wasting tokens), and Okapi BM25 lexical retrieval (rejected for being blind to paraphrased queries)
— before arriving at off-box embeddings with `pgvector`. The platform demonstrates that a
multi-service LLM product can run at effectively zero infrastructure cost while remaining
multi-tenant, resource-governed, and resilient to free-tier constraints.

---

## 1. What DevAssist AI Is

DevAssist AI is a single web application that a logged-in developer or student uses as a hub for
AI-assisted work. From one dashboard the user reaches eight features:

| # | Feature | What it does | Frontend page |
|---|---------|--------------|---------------|
| 1 | **Global AI** | General-purpose programming/study chat with persistent, per-user, multi-thread history. | `global.html` |
| 2 | **Secret AI** | Upload a PDF and ask questions answered *only* from that document (RAG). | `secret.html` |
| 3 | **Code Analyzer** | Paste code; get structured issues, an optimized version, and complexity analysis. | `code-analyzer.html` |
| 4 | **VoidMain** | LeetCode-style online judge: problems, submissions, verdicts, leaderboard. | `voidmain.html`, `vm-*.html` |
| 5 | **Online Compiler** | Zero-setup multi-language code execution in the browser. | `online-compiler.html` |
| 6 | **Ignite** | AI project builder: one prompt → a complete multi-file web project with live preview, ZIP export, AI edits, and resume. | `ignite.html` |
| 7 | **Circuit** | Visual, animated, step-by-step explainer for algorithms, concepts, and personal roadmaps. | `circuit.html` |
| 8 | **Offline Studio** | Fully offline Chat + Docs RAG that runs against a local model (Ollama), no cloud, no login. | `local-ai.html` |

All eight sit behind one Supabase login (except Offline Studio, which is deliberately public and
runs with no server at all). Every cloud LLM feature draws from the same per-user daily token
budget (§7).

---

## 2. High-Level Architecture (three independently deployed services)

```
                         Browser (Vercel static frontend)
                         HTML / CSS / vanilla JS, no framework
                                     │
             Supabase JWT attached by authFetch() on every request
                                     │  HTTPS (REST + text streaming)
                                     ▼
                 ┌───────────────────────────────────────────┐
                 │  Spring Boot 3 Gateway  (Java 21, Docker)   │  ── JPA ──►  Supabase PostgreSQL
                 │  Render.com                                 │             (+ pgvector extension)
                 │  • verifies JWT (custom JwtFilter/JwtUtil)  │             per-user isolation by
                 │  • per-user authorization                   │             email / Supabase UUID
                 │  • persists all app state                   │
                 │  • proxies AI traffic, streams unbuffered   │
                 └───────────────────┬───────────────────────┘
                                     │  REST + streaming
                                     ▼
                 ┌───────────────────────────────────────────┐
                 │  FastAPI AI Engine   (Python 3.11)          │
                 │  Render.com                                 │
                 │  • single LLM choke point: safe_generate()  │──►  Groq API  (LLM inference)
                 │  • token ledger (budget check + record)     │──►  Supabase edge fn `embed`
                 │  • pgvector RAG retrieval                    │        (gte-small, 384-dim)
                 │  • thread-locked in-memory caches           │──►  (NVIDIA NIM registered, off)
                 └───────────────────────────────────────────┘

  Supabase provides: Auth (JWT), Storage (uploaded PDFs), PostgreSQL (PgBouncer transaction pool),
                     pgvector (document_chunks), and the gte-small embedding edge function.
  Wandbox provides:  remote sandboxed code compilation/execution for VoidMain + Online Compiler.
  KeepAliveService:  the backend pings the AI engine every 14 min to defeat free-tier cold starts.
```

**Why three services.**
- The **frontend** is pure static files — cheapest possible hosting, instant global CDN on Vercel,
  and it is also mirrored into the backend's `resources/static/` so the whole app can be served
  self-contained by Spring Boot if needed.
- The **Spring Boot gateway** is the single trust boundary. It is the only component that verifies
  JWTs, enforces per-user ownership, and touches the relational database for application state.
- The **FastAPI AI engine** isolates all LLM/ML concerns (prompting, streaming, retrieval, token
  metering) so the free-tier Python instance can boot instantly (heavy libraries are lazy-imported)
  and be restarted without losing durable state (all persistence goes back through the backend / DB).

---

## 3. Technology Stack

| Layer | Technology (as deployed today) |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript (no framework), Monaco editor, highlight.js, Chart.js, jsPDF, JSZip; hosted on **Vercel** |
| API gateway / core | **Spring Boot 3**, **Java 21**, Maven, Spring Security (custom JWT filter), Spring Data JPA, Docker; hosted on **Render.com** |
| AI service | **Python 3.11**, **FastAPI**, Uvicorn, Groq SDK, psycopg2, pypdf; hosted on **Render.com** |
| LLM (cloud) | **Groq API**, default model `openai/gpt-oss-120b`, with a registry of alternates: `openai/gpt-oss-20b`, `groq/compound`, `groq/compound-mini`, `qwen/qwen3-32b`, `meta-llama/llama-4-scout-17b-16e-instruct` |
| LLM (provider abstraction) | Pluggable `PROVIDER_REGISTRY` — **Groq** active, **NVIDIA NIM** (`deepseek-ai/deepseek-v4-pro`) registered for one-env-var switch-back |
| LLM (offline) | **Ollama** running a local model (e.g. Llama 3 / gemma) on `localhost:11434`, driven from the browser in Offline Studio |
| RAG | **pgvector** (Postgres extension) vector store; embeddings from the **Supabase `gte-small` edge function** (384-dim); `pypdf` extraction; pure-Python paragraph-aware chunker; **fail-open full-text fallback** |
| Database | **PostgreSQL (Supabase)** via **PgBouncer transaction pooling**, Row-Level Security on ledger/session tables |
| Auth | **Supabase Auth** (JWT; email/password + Google OAuth) |
| File storage | **Supabase Storage** (uploaded PDFs) |
| Code execution | **Wandbox** public remote sandbox |
| Resilience | Keep-alive pinging, retry-with-backoff around LLM calls, per-user token ledger, lazy imports |

**Key dependency note (free-tier discipline):** the AI engine's `requirements.txt` deliberately
contains **no compiled ML stack** (no PyTorch, no FAISS, no sentence-transformers). Embeddings are
produced by Supabase's edge function, and vectors are stored/searched in Postgres — so the 512 MB
Render instance never loads a model. This is what makes semantic RAG affordable here.

---

## 4. End-to-End Request Lifecycle (a single Global-AI message)

1. User types in `global.html`. `auth-guard.js:requireAuth()` has already confirmed a session at
   `DOMContentLoaded`.
2. `authFetch()` attaches the Supabase JWT and calls the backend `POST /api/global-chat/ask`.
3. Spring Security's `JwtFilter` verifies the JWT (via `JwtUtil`, which accepts both legacy HS256
   *and* Supabase ES256 through cached JWKS). The controller derives the owner email from the token
   (never from the body) and forwards the request to the AI engine, adding `user_email`.
4. The AI engine route calls `services/global_ai.py:global_chat()`, which builds the system/user
   prompt and calls `core/llm.py:safe_generate()`.
5. `safe_generate()` — the single choke point for *all* LLM traffic — estimates the request size,
   calls `token_ledger.check_budget()` (pre-flight admission), and on success calls Groq.
6. Groq's response usage is recorded via `token_ledger.record_usage()` (post-paid settlement,
   atomic dual upsert into `user_daily_usage` + `global_daily_usage`).
7. The answer streams back through the backend to the browser, which renders it with a typing
   animation and refreshes the 🔋 token meter. The turn is persisted to `global_messages`.

If admission fails, the engine returns HTTP 429 `{"status":"quota","scope":"user"|"global"}` (or,
for streaming routes, an in-band `ERROR: [quota:scope] …` line) and the frontend stops retrying and
shows the message.

---

## 5. Feature Deep-Dives

### 5.1 Authentication & User Management
- **Supabase Auth** issues JWTs (email/password and Google OAuth).
- The backend verifies every protected request in a custom `JwtFilter`; `JwtUtil` validates **both**
  legacy HS256 (shared `SUPABASE_JWT_SECRET`) **and** ES256 asymmetric tokens via Supabase JWKS
  (`/auth/v1/.well-known/jwks.json`, cached, kid-based). *This dual verification was a critical
  fix — the project's Supabase instance signs with ES256, so an HS256-only verifier had been
  returning 403 on every authenticated route.*
- `AuthController` / `AuthService` mirror the Supabase user into the local `users` table so
  relational features can reference the identity.
- **Authorization principle:** the owner identity is always derived **server-side from the JWT**,
  never trusted from the request body. Cross-user access to another user's resource returns **404**
  (existence is not leaked).
- A few endpoints are intentionally public: health checks, and two read-only history endpoints the
  AI engine calls back without a JWT.

### 5.2 Global AI — general chat
- Pages/route: `global.html` → backend `GlobalChatController` (`/api/global-chat/*`: create, list,
  get, ask, local-ask, pin, rename, delete) → AI engine `/global-ai` (and `/local-ai` fallback).
- Full persistence in PostgreSQL: multi-thread sidebar, pin/rename/delete/search, history reload
  across sessions (entities `GlobalChatThread`, `GlobalMessage`).
- **Conversation memory:** recent turns are included in the prompt so the assistant is context-aware
  across a session.
- **Model selection:** the user can pick any of the registered Groq models per request.
- **Persona:** the system prompt (`services/global_ai.py`) makes it answer like a senior engineer —
  lead with the answer, code blocks for code, no filler openers.

### 5.3 Secret AI — document Q&A (pgvector RAG) — *core contribution*
Pages/route: `secret.html` → backend `AiController` (`/ai/upload/{userId}`, `/ai/documents/{userId}`,
`/ai/rag`, `/ai/rag/{docId}`, session endpoints) → AI engine `/upload-doc` and `/rag-ask`
(streamed `text/plain`).

**Pipeline as implemented now (`api/api_server.py:_pgvector_context` + `rag/pgvector_store.py` +
`core/embeddings.py`):**
1. **Extract** — `rag/document_loader.py:load_pdf` pulls text with `pypdf`; the document is fetched
   from Supabase Storage with URL sanitization (spaces → `%20`) and automatic repair of
   base64-corrupted PDF uploads.
2. **Chunk** — `rag/text_splitter.py:split_text` is a pure-Python paragraph-aware splitter.
3. **Embed** — `core/embeddings.py:embed_texts` calls the **Supabase `gte-small` edge function**
   (`/functions/v1/embed`), returning **384-dimensional** vectors. *No ML library runs in the engine.*
4. **Index** — `rag/pgvector_store.py:index_document` bulk-inserts chunks + embeddings into the
   `document_chunks` table (Postgres `vector(384)` column), idempotent on `(document_key, chunk_index)`,
   keyed by the document's stable Storage URL. Indexing happens **once per document**
   (`is_indexed()` guard); subsequent questions reuse it.
5. **Retrieve** — the question is embedded (`embed_query`) and the top-`k` (`RAG_TOP_K`, default 6)
   chunks are selected by **cosine distance** using an **HNSW index** (`embedding <=> query`), then
   **re-ordered by document position** so the assembled context reads coherently.
6. **Generate** — the assembled context (bounded to `RAG_CONTEXT_CHARS`, default 8000) is passed to
   `services/global_ai.py:global_chat(..., has_file=True)`, which uses a strict *document-only*
   system prompt (answers only from the supplied text; out-of-scope questions are redirected to
   Global AI). Generation goes through the token-governed `safe_generate()`.

**Fail-open / rollback design.**
- If `RAG_MODE=pgvector` and *any* step throws, the request falls back automatically to
  **full-text mode**: extract the first 30,000 characters, cache by document key, and answer from
  that. This favors availability over strict retrieval — a question is never failed because
  retrieval hiccuped.
- Setting `RAG_MODE=fulltext` disables retrieval entirely — an **instant rollback** with no code
  change or redeploy logic.

**Per-session memory.** Chat history is keyed by `session_id`, held in a lock-guarded dict, seeded
from the database on first request of a session, and the last 5 Q/A pairs (answers truncated to 300
chars) are prepended inside a `<conversation_history>` tag.

**The retrieval story — four stages, each shift forced by a concrete problem.**
This is the honest engineering narrative behind Secret AI, and it is the paper's best Discussion
material. Retrieval was not designed once; it evolved through four stages, and *each* move was
forced by a specific, measurable failure of the previous one — the classic "we tried X, hit
problem Y, so we shifted to Z" arc.

- **Stage 1 — FAISS + `all-MiniLM-L6-v2` embeddings (true semantic search).**
  The first prototype (`rag/vector_store.py`) did real vector retrieval: sentence-transformer
  embeddings indexed in a FAISS `IndexFlatL2`.
  **Problem that forced the shift:** on Render's **512 MB** free tier, the compiled ML stack
  (PyTorch + FAISS + sentence-transformers) **broke the build with timeouts** and, when it did
  build, **OOM-killed the instance** at runtime. The heavy dependencies were removed from
  `requirements.txt` in commit `91712fe`, which left this whole pipeline as dead code. Semantic
  retrieval was correct in principle but simply **unaffordable** on the memory/compute budget.

- **Stage 2 — full-text stuffing (a stopgap with no retrieval at all).**
  With embeddings gone, `/rag-ask` fell back to the crudest possible approach: extract the entire
  PDF, **truncate to the first 30,000 characters**, and stuff that into the prompt in
  "document-only" mode.
  **Problems that forced the shift:** (a) anything past ~30 K chars (~10–15 pages) was **invisible**
  — questions about later pages of a long document simply could not be answered; and (b) **every**
  question spent **~7.5 K prompt tokens** on mostly-irrelevant text, which is expensive against the
  shared daily token budget. It kept the feature alive, but it was neither accurate on long
  documents nor cheap.

- **Stage 3 — BM25 lexical retrieval (the lightweight middle-ground we adopted next).**
  To restore genuine chunk-level retrieval **without any compiled ML dependency**, the next design
  (approved 2026-07-10, `RAG_IMPLEMENTATION_PLAN.md`) was **Okapi BM25** over paragraph-aware chunks
  via the pure-Python `rank-bm25` package (depends only on numpy, already installed). BM25 was
  deliberately chosen over TF-IDF (weaker for QA) and over remote embedding APIs (an extra vendor,
  latency, cost) — the goal was full-document coverage, ~zero memory overhead, and a token drop from
  ~7.5 K to an expected ~2–2.5 K per question.
  **Problem that forced the final shift:** BM25 ranks purely on **lexical overlap** — it matches
  words, not meaning. A user who asks a question using **different vocabulary** than the document
  (paraphrase, synonyms, a conceptual question) can miss the relevant chunk entirely. For a
  document-Q&A assistant, that semantic blind spot is a real quality ceiling. So before BM25 became
  the permanent solution, it was **superseded** by the stage-4 design (which is why `rank-bm25`
  never entered `requirements.txt` and BM25 has no commit in the history).

- **Stage 4 — pgvector + Supabase `gte-small` (the shipped, current design).**
  The key insight that finally made **semantic** retrieval affordable on the free tier: **move the
  embedding model off the compute box.** Embeddings are generated by a **Supabase edge function**
  (`gte-small`, 384-dim), and the vectors are stored and searched in **Postgres via the `pgvector`
  extension** (HNSW cosine index). The engine now gets true semantic retrieval — it understands
  paraphrase and doesn't depend on word overlap, fixing exactly BM25's weakness — while running
  **zero ML libraries** and keeping a flat memory footprint. Shipped 2026-08-09 (commit `1d9bd02`);
  a fail-open full-text fallback and the `RAG_MODE` switch remain for safety.

**The one-line arc for the paper:** *semantic-but-too-heavy (FAISS) → no-retrieval stopgap
(full-text) → lexical-but-affordable (BM25) → semantic-and-affordable (pgvector with off-box
embeddings).* The lesson: on a hard memory budget you don't have to give up semantic retrieval —
you relocate the model, not remove it.

> **Note for the author:** the older `RAG_IMPLEMENTATION_PLAN.md` and `IEEE_PAPER_PROMPT.md`
> present **BM25 as the final design**. That is stale. In the paper, present BM25 as **Stage 3 — an
> intermediate step that was superseded** — and cite **pgvector** as the shipped system. (See §14.)

### 5.4 Code Analyzer
- Page/route: `code-analyzer.html` → backend `CodeAnalyzerController` (`POST /ai/analyze`, JWT) →
  AI engine `POST /code-analyze`.
- The engine runs light heuristic pattern detection (`detect_pattern`, `build_optimization_hint`)
  and prompts the LLM for **strict JSON**: detected errors, improvement suggestions, an optimized
  version of the code, and current-vs-optimal time/space complexity.
- The UI renders these as separate panels: issues, suggestions, an optimized-code view with a
  copy button and an original-vs-optimized diff, and a **Chart.js** graph visualizing the
  complexity improvement (e.g. O(n²) → O(n)). Input is capped (5,000 chars) to respect token limits.

### 5.5 VoidMain — competitive-programming judge
- Pages: `voidmain.html` (hub), `vm-problems.html`, `vm-compiler.html`, `vm-history.html`,
  `vm-leaderboard.html`.
- Backend `VoidMainController` (`/vm/*`):
  - `GET /vm/problems`, `GET /vm/problems/{id}` — server-side problem bank (`VmProblem`), seeded by
    `VmDataLoader`.
  - `POST /vm/run` — runs the user's code against **sample** cases only; returns per-case
    input/expected/actual and PASS/FAIL/RUNTIME_ERROR/TLE. For Java, `class Solution` is
    transparently rewritten to `class Main` for execution.
  - `POST /vm/submit` — judges against **hidden** cases with fail-fast semantics; verdicts:
    `Accepted`, `Wrong Answer`, `Compilation Error`, `Runtime Error`, `Time Limit Exceeded`.
    Output comparison uses a `normalize()` helper. Each submission (`VmSubmission`) and the
    leaderboard (`VmLeaderboard`) are persisted.
  - `GET /vm/submissions/{username}`, `GET /vm/leaderboard`, `GET /vm/stats/{username}`.
  - `POST /vm/execute` — the free-form multi-language compiler (shared with Online Compiler).
- **Security property:** all code execution is delegated to **Wandbox**, a remote sandbox, so
  untrusted user code never runs on the application servers.

### 5.6 Online Compiler
- Page `online-compiler.html`; a Monaco-based browser IDE with stdin support; compiles/executes via
  the same Wandbox path (`/vm/execute`). Zero-setup practice environment.

### 5.7 Ignite — AI project builder — *flagship feature*
- Page `ignite.html` → backend `ProjectBuilderController` (`/api/project-builder/{plan,generate-file,edit}`)
  + `IgniteProjectController` (`/api/project-builder/projects` CRUD) → AI engine
  `services/project_builder.py` via `core/llm_providers.py`.
- **Incremental generation:** one LLM call produces a structured **plan** (file list + descriptions);
  then **one streaming call per file**, streamed token-by-token through the Spring Boot proxy
  (`ResponseEntity<StreamingResponseBody>`, async dispatch) to the browser. This bounds every
  request's context and latency — essential under Groq's 8 K-tokens/min window.
- **Provider abstraction:** `llm_providers.py` defines an `LLMProvider` protocol and a
  `PROVIDER_REGISTRY`; adding a vendor is one class + one registry entry. Groq is active; NVIDIA NIM
  remains registered as a switch-back (abandoned live when its DeepSeek queue jammed with ~600
  queued requests → 90 s timeouts).
- **Live preview:** generated projects render in a sandboxed iframe; because the sandbox's opaque
  origin cannot fetch parent `blob:` URLs, the preview builder **inlines CSS/JS and converts assets
  to `data:` URLs**, folding the project into one document. Desktop/tablet/mobile viewport toggle.
- **AI editing:** the user selects a file and describes a change; the edit endpoint regenerates that
  file.
- **ZIP export** of the whole project in-browser (JSZip).
- **Persistence & resume:** the `ignite_projects` table (owner email from JWT, plan JSON, files
  JSON, status) with full CRUD. The UI auto-saves after the plan, after each file, on completion,
  and on edits (a serialized save queue). A "MY PROJECTS" start screen lists saved projects;
  resuming re-enters the generation loop and **skips already-completed files** — so a session
  interrupted by a quota limit or disconnect continues where it left off.
- **Rate limiting:** `RateLimitService` (per-user sliding window) protects credits; context budget
  and max file tokens are env-tunable; Groq 413 "rate_limit_exceeded" is classified *busy* (retry),
  and the backend async timeout is 300 s.

### 5.8 Circuit — visual step-by-step explainer
- Page `circuit.html` → backend `CircuitController` (`/api/circuit/ask`) + `CircuitSessionController`
  (`/api/circuit/sessions` CRUD) → AI engine `/circuit/ask` (`services/circuit.py`).
- The LLM returns a **strict JSON "circuit spec"** (never HTML/JS), validated by Pydantic and
  sanitized (only `<b>` and `<span class="mono">` survive). Four visualization types:
  `array` (binary search), `bars` (sorting), `flowchart` (roadmaps/processes), `text-steps`
  (anything else). A malformed reply gets exactly one "fix your JSON" retry, then a friendly error.
- For **personal roadmaps** the model first runs a short **interview** (3–5 tap-option questions)
  before drawing, so the map starts from the asker's real situation.
- Sessions (a board of sub-circuits + transcript) persist per user in `circuit_sessions`, so a user
  can reopen and continue. Some visualizations are **client re-simulatable** with custom inputs at
  zero extra tokens. All generation flows through `safe_generate()` (so it is token-governed too).

### 5.9 Offline Studio — fully local, no cloud, no login
- Page `local-ai.html` — a **public, no-auth, frontend-only** feature. Provides Chat + Docs (RAG)
  that run entirely on the user's machine via **Ollama** (`localhost:11434`); document RAG uses
  in-browser `pdf.js` extraction and `nomic-embed` embeddings.
- Ships as an installable **PWA** (`manifest.json` + `service-worker.js`) with an "OFFLINE" badge and
  a live connection pill. The setup card walks the user through the one-time Ollama install and the
  every-time `ollama serve` step. This is the platform's **privacy escape hatch**: nothing leaves
  the device.

### 5.10 Supporting subsystems
- **Activity logging:** `UserActivityController` (`/api/activity/log`, `/api/activity/recent/{userId}`)
  surfaces recent actions on the dashboard.
- **Dashboard** (`dashboard.html`): the authenticated hub linking every feature; carries a
  3D "DevAssist Core" node and a locked workflow-node layout.
- **Health endpoints** on both services; **`KeepAliveService`** pings the engine every 14 minutes.
- **Usage transparency:** `UsageController` (`GET /api/usage`, JWT) proxies the engine's usage; a
  🔋 battery-style meter appears on all cloud AI feature pages.

---

## 6. Data Model (PostgreSQL via Supabase)

Every application row is owned by a user (email, which is this app's user id everywhere, backed by
the Supabase UUID). Schema is applied through explicit migration scripts in `db/migrations/`
(`spring.jpa.hibernate.ddl-auto=none` — never Hibernate auto-DDL).

| Table | Owner / key | Purpose |
|---|---|---|
| `users` | `supabase_id` | Local mirror of the Supabase identity. |
| `global_chats` / `global_messages` | `supabase_user_id` | Global AI threads and messages. |
| `documents` | `user_id` | Uploaded-PDF metadata + Storage path (Secret AI). |
| `chat_sessions` / `secret_messages` | `user_id` | Per-document doc-chat sessions and messages. |
| `document_chunks` | `document_key`, `user_id` | **RAG store**: `content` + `vector(384)` embedding; HNSW cosine index; unique `(document_key, chunk_index)`. |
| `vm_problems` / `vm_submissions` / `vm_leaderboard` | `username` | VoidMain judge state. |
| `ignite_projects` | `user_email` | Saved projects (plan JSON, files JSON, status) for resume. |
| `circuit_sessions` | `user_email` | Saved Circuit boards (payload JSON, sub-circuit count). |
| `user_activity` | `user_id` | Dashboard activity feed. |
| `user_daily_usage` | `(user_email, usage_date)` | **Token ledger** — per-user daily prompt/completion/total. |
| `global_daily_usage` | `usage_date` | **Token ledger** — app-wide daily pool counter (O(1) atomic). |
| `token_usage` | `(user_email, date)` | *Legacy* single-table ledger, kept until the new ledgers are dropped-verified. |

**Row-Level Security** is enabled (with no policies) on the ledger and session tables, so PostgREST
`anon`/`authenticated` roles cannot touch them; the backend/engine connect as the table owner
(bypassing RLS). The `document_chunks` table requires the `vector` extension
(`create extension if not exists vector`).

---

## 7. Token Governance — *the strongest technical contribution*

**Problem.** All users share **one** free-tier LLM API key with a hard **200 K tokens/day** ceiling.
Any single user could exhaust it for everyone.

**Design — shared daily pool with a per-user hard quota.** Three env-tunable numbers
(`services/token_ledger.py`):
- `AI_PROVIDER_DAILY_TOKENS` — provider capacity (default **200 000**).
- `AI_EMERGENCY_RESERVE_TOKENS` — reserve that is **never spent** (default **10 000**); it absorbs
  post-paid overshoot, since actual usage is only known *after* a call completes.
- Derived usable pool `AI_GLOBAL_DAILY_TOKENS` = provider − reserve (default **190 000**).
- `AI_USER_DAILY_TOKENS` — per-user daily cap (code default **25 000**; env-tunable).

**Enforcement is two-phase:**
1. **Pre-flight admission** (`check_budget`): before every LLM call, cost is estimated as
   `len(prompt_chars)/4 + reserved max_tokens`. If the estimate would breach either the user cap or
   the global pool, the request is rejected immediately with HTTP 429 and `status:"quota"` (distinct
   from `"busy"` for provider errors — the frontend stops retrying only on quota).
2. **Post-paid recording** (`record_usage`): providers report exact usage (for Groq streaming, from
   the `x_groq.usage` field of the final chunk) via a `usage_callback`; the ledger records it.

**Atomicity.** `record_usage` upserts **both** the user row and the global row in a **single
transaction** with additive `x = x + delta` updates, so concurrent requests under PgBouncer
transaction pooling can never lose or drift counts. Rows are keyed by UTC date → **daily reset is
automatic** (a new date is a fresh budget; no cron job).

**Fail-open.** If the database is unreachable, `check_budget` **allows the call** — the budget
protects free-tier credits, but it must never take the app down. A deliberate, documented trade-off.

**Scope.** Enforcement covers **every** cloud LLM feature (Global AI, Secret AI, Code Analyzer,
Ignite, Circuit) because they all funnel through the single `safe_generate()` choke point. All
token-consuming routes require a JWT.

**In-band stream errors.** A stream that already returned HTTP 200 cannot change its status code, so
a mid-stream quota breach emits a tagged line `ERROR: [quota:user|global] …` that the frontend
parses to stop retries and show the message.

**Transparency.** `GET /api/usage` returns remaining user/global budget with a prompt/completion
breakdown and the emergency reserve; the 🔋 meter renders it on every AI page.

---

## 8. Security Model

- **Single trust boundary** at the Spring Boot gateway; every protected route verifies the
  Supabase JWT (HS256 **and** ES256/JWKS).
- **Owner identity always from the JWT**, never the body; cross-user access returns **404**.
- **All secrets via environment variables** — no real credential is ever a default in a
  committed file (see §9 and `CLAUDE.md`).
- **Untrusted code execution fully externalized** to the Wandbox sandbox.
- **Streaming needed explicit Spring Security handling** of the `ASYNC` and `ERROR` dispatchers
  (`SecurityConfig` permits them). *Lessons-learned anecdote: before this, the async re-dispatch of
  a `StreamingResponseBody` arrived anonymous, so every backend error surfaced to the client as an
  empty 403.*
- **CORS** is configured for the deployed frontend origin(s).
- **RLS** on ledger/session tables blocks direct PostgREST access.

---

## 9. Configuration & Environment Variables

Secrets are supplied only through the environment; committed files hold placeholders. Real values
live only in gitignored files (`local-secrets.ps1` for the backend, `ai-engine/.env` for the engine)
and in the Render/Vercel dashboards.

**Backend (Spring Boot) — Render env:**
`SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD` (`sync:false`),
`SUPABASE_JWT_SECRET` (`sync:false`), `SUPABASE_SERVICE_ROLE_KEY` (`sync:false`),
`AI_ENGINE_URL` (`sync:false`).

**AI engine (FastAPI) — Render env (`ai-engine/render.yaml`):**
`GROQ_API_KEY`, `DATABASE_URL`; Ignite: `NVIDIA_NIM_API_KEY`, `PROJECT_BUILDER_PROVIDER=groq`,
`PROJECT_BUILDER_MODEL_GROQ=openai/gpt-oss-120b`,
`PROJECT_BUILDER_MODEL_NVIDIA=deepseek-ai/deepseek-v4-pro`; token pool:
`AI_PROVIDER_DAILY_TOKENS=200000`, `AI_EMERGENCY_RESERVE_TOKENS=10000`, `AI_USER_DAILY_TOKENS`
(see §14 finding); RAG: `RAG_MODE=pgvector`, `RAG_TOP_K=6`, `RAG_CONTEXT_CHARS=8000`,
`EMBEDDING_EDGE_URL`, `EMBEDDING_EDGE_KEY`.

**Frontend:** `supabase-config.js` (public anon key + URL), `api-config.js` / `auth-guard.js`
(`BACKEND_URL`), `vercel.json`.

---

## 10. Deployment (from scratch to production)

**Live URLs (Render Hobby / Vercel):**
- Frontend: `https://devassist-ai.vercel.app` (Vercel)
- Backend: `https://devassist-backend-kpa2.onrender.com` (Render)
- AI engine: `https://devassist-ai-engine.onrender.com` (Render)

**One-time provisioning.**
1. **Supabase:** create the project; enable Auth (email/password + Google); create a Storage bucket
   for PDFs; run every migration in `db/migrations/` in the SQL editor (this creates
   `document_chunks` and installs the `vector` extension, the two usage ledgers, `ignite_projects`,
   and `circuit_sessions`); deploy the `embed` edge function (gte-small) under
   `supabase/functions/embed`.
2. **Render — backend:** Docker service from `backend/devassist-backend/Dockerfile`; set the env
   vars in §9. Deployed as a container.
3. **Render — AI engine:** Python runtime; build `pip install -r requirements.txt`; start
   `uvicorn api.api_server:app --host 0.0.0.0 --port 10000`; set the env vars in §9. (Both Render
   services are described declaratively in `render.yaml` / `ai-engine/render.yaml` for Blueprint
   deploys.)
4. **Vercel — frontend:** static deploy of `frontend/`; set the Supabase URL/anon key and
   `BACKEND_URL`.

**Runtime resilience.** `KeepAliveService` pings the AI engine every 14 minutes so Render's
free-tier spin-down doesn't cold-start it on the next real request. Cold starts still add ~60–90 s
of first-request latency after long idle periods.

**Local development.** `./run-local.ps1` starts the AI engine (`:8000`), backend (`:8080`), and
frontend (`:5500`), loading secrets from `local-secrets.ps1`; open `http://localhost:5500/index.html`.

---

## 11. Testing & Engineering Practices

- **Test suites (verified 2026-08-22):** **122 pytest** test functions in `ai-engine/tests/`,
  **90 JUnit** `@Test` methods across 16 files in `backend/.../src/test/`. The Groq client and the
  token-ledger database are always mocked — tests burn no API credits and touch no live database.
  (The lone expected failure is `DevassistBackendApplicationTests`, the full-context load test that
  needs live DB credentials.)
- **Backend:** Clean Architecture with strict layers (Controller → Service → Repository → Entity),
  SOLID, constructor injection, Java records for DTOs, Java 21 features (records, pattern matching,
  text blocks), JUnit 5 + Mockito.
- **AI engine:** PEP 8, full type hints, `async def` route handlers, all shared mutable state
  lock-guarded (`rag_cache`, `doc_chat_history`, `global_chat_history`), heavy libraries
  lazy-imported inside functions.
- **Deployment:** three-service, CI-less; config via `render.yaml` and dashboard env vars.

---

## 12. Notable Engineering Decisions Forced by Free-Tier Constraints (Discussion material)

1. **Lazy imports** of heavy libraries → instant cold start on Render.
2. **RAG redesigned across four stages, each forced by a real failure** (full story in §5.3):
   FAISS+MiniLM (build timeouts + OOM on 512 MB) → 30 K full-text stuffing (loses long docs,
   ~7.5 K tokens/question) → BM25 lexical retrieval (affordable, but blind to paraphrase) →
   **pgvector + gte-small edge-function embeddings** (semantic retrieval with **zero** server-side
   ML), plus a fail-open full-text fallback and an instant `RAG_MODE` rollback switch. The takeaway:
   on a hard memory budget you relocate the embedding model (to an edge function), you don't drop
   semantic retrieval.
3. **Incremental per-file generation** in Ignite to fit Groq's 8 K-tokens/min window.
4. **The entire token-governance layer** exists because one API key is shared by all users.
5. **Keep-alive pinging** between services to defeat free-tier spin-down.
6. **Provider-registry abstraction** after a real vendor outage (NVIDIA NIM queue jam) forced a
   same-day provider swap by changing one env var.
7. **Removal of compiled dependencies** (PyTorch/FAISS) from `requirements.txt` to resolve Render
   build timeouts.

---

## 13. Honest Limitations & Future Work

**Limitations.**
- Free-tier LLM quotas cap throughput; latency depends on third-party APIs (retry/backoff around
  each call; 90 s provider timeout in Ignite).
- Ignite generates **frontend-only** projects (no backend code generation yet).
- The RAG *fallback* text cache and per-session chat history are **in-memory per instance**, so they
  reset on restart (durable state — chunks, chats, projects — lives in Postgres and survives).
- Code execution relies on the public **Wandbox** API (availability not guaranteed).
- Retrieval quality depends on the gte-small embedding edge function being reachable; if it fails,
  the system falls back to bounded full-text (loses the tail of long documents).
- The judge's `normalize()` collapses newlines, which can mis-verdict multi-line-output problems.
- Token estimation (`chars/4`) is a heuristic; the emergency reserve absorbs the error, but
  tokenizer-exact admission is future work.
- Single free-tier instance per service; no horizontal scaling (a shared cache like Redis would be
  needed first).

**Future work.** Backend generation in Ignite; hybrid lexical+semantic retrieval; a shared cache
for horizontal scale; exact tokenizer-based admission; per-feature budget sub-allocations; more
judge languages and a contest mode; provider auto-failover; mobile-responsive layouts.

---

## 14. Supervisor's Findings — corrections & things to verify

*(Written in the senior-developer/reviewer role requested. These are flagged, not silently fixed.)*

1. **RAG documentation is stale in two files — and understates the story.** `IEEE_PAPER_PROMPT.md`
   (§3.3, §8) and `RAG_IMPLEMENTATION_PLAN.md` present an **Okapi BM25 lexical** pipeline as the
   *final* design. In reality BM25 was **Stage 3** of a four-stage evolution and was **superseded
   before shipping** (git confirms `rank-bm25` never entered `requirements.txt` and BM25 has no
   commit). The **shipped** system (`api_server.py`, `rag/pgvector_store.py`, `core/embeddings.py`,
   migration `2026-08-09_create_document_chunks.sql`, `render.yaml`) uses **pgvector semantic
   retrieval with gte-small (384-dim) edge-function embeddings**. **In the paper, tell the full arc
   (§5.3): FAISS → full-text → BM25 → pgvector, and cite pgvector as the shipped system — do not
   present BM25 as final.** This master doc reflects the real system. *(Recommend updating or
   retiring the two stale files so there is no contradictory source.)*

2. **Per-user token cap in `render.yaml` equals the whole pool.** Both `render.yaml` files set
   `AI_USER_DAILY_TOKENS=190000`, which is identical to the derived usable global pool (190 000).
   With that value a **single user can drain the entire shared pool**, defeating the per-user quota
   that is the feature's whole point. The code default is 25 000; project memory notes live prod was
   run at ~20 K/user. **Action: confirm the intended per-user value and set it in the Render
   dashboard** (the committed `render.yaml` is currently uncommitted-modified — good time to fix).

3. **RAG context is re-truncated at generation.** `_pgvector_context` assembles up to
   `RAG_CONTEXT_CHARS` (8 000) of retrieved chunks, but `services/global_ai.py:global_chat` then
   slices `file_text[:5000]` when building the document-only prompt. So the last ~3 000 chars of
   retrieved context are silently dropped. **Action: align the two limits** (either lower
   `RAG_CONTEXT_CHARS` to 5 000, or raise the prompt slice) so retrieval isn't wasted.

4. **Known tech debt carried from `CLAUDE.md` (still open):**
   - `normalize()` in the VoidMain judge collapses newlines → possible false "Wrong Answer" on
     multi-line-output problems.
   - The AI engine loads doc-chat history from `GET {BACKEND_URL}/api/messages/{id}`, but no backend
     controller maps that path, so doc-chat history seeding **fails silently** on every doc chat.
     (Non-fatal — the request still answers — but session memory isn't restored from DB.)

5. **Uncommitted working state.** `git status` shows `render.yaml` and `ai-engine/render.yaml`
   modified and a new `.github/` directory untracked. The pgvector RAG, Circuit, Offline Studio, and
   token ledger are all **already committed** (commit `1d9bd02` and follow-ups). Nothing here blocks
   the paper, but the two `render.yaml` edits should be reviewed/committed (see finding #2).

---

## 15. Suggested IEEE Paper Metadata

- **Title candidates:**
  - "DevAssist AI: A Unified, Resource-Governed Multi-Service LLM Platform for Developer Assistance
    on Free-Tier Cloud Infrastructure"
  - "Engineering a Multi-Tenant LLM Developer Platform at Zero Infrastructure Cost"
- **Keywords:** Large Language Models; Retrieval-Augmented Generation; pgvector; Developer Tools;
  Microservices; Token Budgeting / Resource Governance; Code Generation; Online Judge; Cloud
  Deployment.
- **Framed contributions:** (1) a unified multi-tool AI developer platform on a three-service
  microservice architecture; (2) an atomic, fail-open, two-phase (estimate-then-settle)
  token-governance scheme for multi-tenant LLM access over one shared API key; (3) an
  embedding-off-the-box **pgvector** semantic RAG pipeline that delivers full-document Q&A within a
  512 MB memory envelope; (4) incremental streaming project generation with persistence/resume under
  strict rate limits; (5) a case study of engineering LLM products on zero-cost infrastructure.
- **Related-work positioning:** vs. GitHub Copilot / general coding assistants; ChatGPT-style
  document Q&A / RAG; online judges (LeetCode/Codeforces); AI app-builders (v0, GPT Engineer) —
  DevAssist AI's differentiator is unifying all of these behind one auth, one budget governor, and
  one deployment, on free infrastructure.
- **Measurements the author should insert** (do not fabricate): per-provider response latency;
  RAG prompt-tokens/question and answer latency (full-text vs pgvector top-6 on the same document);
  long-document coverage (questions about content beyond the 30 K-char cutoff); embedding/index build
  time for a representative PDF; Ignite generation time per project size.

---

*End of document. Ping me for the next task.*
