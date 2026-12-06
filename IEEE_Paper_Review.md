# Review — DevAssist_AI_IEEE_Paper_Updated.docx

**Reviewed:** 22 August 2026
**Source:** `Desktop/DevAssistAI/DevAssist_AI_IEEE_Paper_Updated.docx` (108 paragraphs, 5 tables, 21 references)

---

## Verdict

A well-written systems paper — the prose quality is genuinely above average, the four-stage retrieval-evolution narrative is compelling, and the candour about free-tier constraints is refreshing.

But as submitted it reads as an **engineering case study, not a research paper**. That is the single thing most likely to cause rejection, and it is fixable.

---

## Must fix — blocking

### 1. There are no results

Section V is the weakest part of the paper. "122 Python tests + 90 Java tests, with the LLM client and ledger database mocked" is not evaluation — mocked tests validate nothing about the paper's actual contributions. Every reviewer will write this comment.

The good news: the numbers are cheap to obtain, because the code paths already exist.

| Experiment | What to measure | Why it matters |
|---|---|---|
| **Retrieval quality** | Hand-label ~30 question/answer pairs over 3–4 documents. Run all four stages (in-process vectors → full-text stuffing → BM25 → pgvector). Report recall@k (k = 1, 3, 5). | Directly proves the central claim that relocating the embedding model preserves semantic quality. Without it, the four-stage story is an anecdote. |
| **Token economics** | Prompt tokens per Secret AI question: full-text stuffing (stated as ~7,500) vs. pgvector retrieval. | One before/after number makes the contribution concrete and quantifies the free-tier benefit. |
| **Latency** | p50 / p95 per endpoint, warm vs. cold start. | Turns the qualitative "cold start of the order of a minute" remark into data. |

Estimated effort: 4–6 hours. This is the highest-leverage change in the entire list.

### 2. Figures are placeholders

Three `[ insert Fig. N here ]` markers remain in the document.

- **Fig. 1** (three-service architecture) — can be derived from `DevAssistAI-Workflow.drawio`, already in the project folder.
- **Fig. 2** (Secret AI retrieval pipeline + four-stage evolution) — needs drawing.
- **Fig. 3** (estimate-then-settle token governance) — needs drawing.

### 3. Abstract is over length

Currently ~350 words; IEEE conventions call for 150–250. Cut the enumeration of the eight tools — the introduction already lists them in full, so the abstract repeats itself.

---

## Should fix — reviewers will flag these

### 4. Reframe the novelty

"Eight tools behind one login" is aggregation, not a research contribution, and leading with it undersells the work. The two genuinely publishable ideas are currently buried in Section IV:

1. **Estimate-then-settle admission control** with an atomic dual-upsert ledger, enabling many users to share a single free API key.
2. **Relocating the embedding model off-box** to a managed edge function, keeping semantic RAG viable inside a 512 MB envelope.

Consider retitling toward those, e.g.:

> *Token Governance and Memory-Constrained Retrieval for Multi-Tenant LLM Platforms on Free-Tier Infrastructure*

…and demoting the eight tools to a system-description subsection.

### 5. Fail-open is presented only as a virtue

Section IV-J and Section V-B both frame fail-open as the correct trade-off, which it may well be — but it is also an attack surface. An adversary who can make the database unreachable obtains unmetered token spend. Reviewers will catch this.

Own it explicitly: add a sentence on detection/alerting when the ledger is unavailable, and state why the trade-off still holds.

### 6. The security section ignores prompt injection

Section III-F covers authentication, ownership, and sandboxing well, but omits the LLM-specific threat surface:

- **Secret AI** ingests untrusted user documents into the prompt.
- **Ignite** generates code that is then rendered in a sandboxed preview.
- **Circuit** renders model-produced specifications client-side — a potential XSS path.

A 2026 paper on an LLM platform that does not discuss injection looks dated. One paragraph fixes it.

### 7. References skew old and grey

- 8 of 21 references ([14]–[21]) are vendor URLs with no access dates. IEEE style requires them.
- Related work is concentrated in 2017–2021. SUPERSONIC [12] is the only recent engagement.
- **Section II-C (online judges) has zero citations** — conspicuous for a full subsection.

Add 3–5 references from 2023–2025: RAG surveys, code-generation evaluation (HumanEval / SWE-bench lineage), memory-efficient LLM serving, and at least two on online-judge / automated-assessment systems.

### 8. No artifact-availability statement

Add a repository link and reproducibility note. IEEE venues increasingly expect one, and for a systems paper it materially strengthens the submission.

---

## Polish

- **Table III** (2 rows) does not earn a float. Inline it, or expand with coverage percentage and a test-category breakdown.
- **Numerals**: "roughly seven thousand five hundred prompt tokens" and "thirty thousand characters" should be 7,500 and 30,000 per IEEE style.
- **Unit mismatch**: "90 Java tests across sixteen files" mixes units with the Python count. Normalize the two.
- **Author block**: Sayan Bhowmick is listed with `ravisurya200017@gmail.com`. Verify this is intentional. Institutional addresses are preferred for all authors.
- **Supabase idle pause**: the free tier pauses projects after ~7 days of inactivity. Worth a line in Limitations, since the paper claims continuous free-tier operation.
- **Page budget**: with 5 tables and 3 figures, the paper will likely exceed 8 pages double-column. Tables I and II are the natural candidates for trimming or merging.

---

## Priority order

1. Run the evaluation experiments (§1) — everything else is editing; this one changes the paper's category.
2. Produce the three figures (§2).
3. Reframe the contribution and title (§4).
4. Trim the abstract (§3).
5. Security paragraph + fail-open caveat (§5, §6).
6. References pass (§7), artifact statement (§8), polish list.
