# Spec: RAG Core (CSV catalogue) — V1

**Status:** proposed — do not implement until capability map and this spec are approved.

**Module ids:** `knowledge-csv`, `retrieval`, `rag-answer` (see [capability-map.md](./capability-map.md)).

**Design source:** [RAG_DESIGN.md](../docs/RAG_DESIGN.md). **Product context:** [PRD.md](../docs/PRD.md) FR-5, Milestone 2.

**Delivery priority (2026-12-28 call):** Near-term build is **this RAG vertical only**; all other capability-map modules stay deferred until RAG is functional end-to-end (see [capability-map.md](./capability-map.md)).

## Objective

Deliver the **product kernel** for grounded sales answers: for one business (`business_id`), a question is answered **only** from **mark-ready** knowledge, with **valid citations**, an honest **limit** when evidence is insufficient, or **handoff** when evidence conflicts on price/stock/discount/policy. Stage 1 ingestion is **CSV catalogue only** (no LLM in the parse path).

**Primary users (this version):**

- **Tenant admin / member:** uploads CSV, reviews parse report and catalogue rows, marks ready or withdraws.
- **Developer / integrator:** calls `POST .../rag/.../answer` to validate retrieval and generation before WhatsApp is wired.

**Success looks like:** RAG-001–RAG-012 in § Success Criteria pass in CI; golden eval run is documented before chunking/model changes.

## Tech Stack

| Area | Choice |
|---|---|
| Language | Python 3.12+ |
| API | FastAPI (extend admin service or dedicated RAG routes in monolith) |
| Database | PostgreSQL (source of truth; migrations via `services/migration`) |
| Search (V1) | PostgreSQL full-text search (`tsvector` / `ts_rank`) |
| LLM | OpenAI and/or Google Gemini behind `RAG_LLM_PROVIDER` |
| Storage | Object/file ref for uploaded CSV bytes (`knowledge_source.storage_ref`) |

Vectors (`knowledge_chunk_embedding`) and hybrid rank are **deferred** (V2).

## Commands

Assumes monorepo layout from [AGENTS.md](../../AGENTS.md) and [README](../README.md) when services are present in the working tree.

```shell
uv sync --extra dev
uv run python -m services.migration.main upgrade
uv run python -m services.admin.main                    # API incl. knowledge + RAG routes
uv run pytest                                           # unit + integration; Postgres tests need TEST_DATABASE_URL
docker compose up --build                               # local Postgres (5433), migrate, admin :8000
```

**Eval (after golden file exists):**

```shell
uv run python -m scripts.eval_rag --dataset artifacts/eval/rag_golden.yaml
```

(Exact script path to be added in implementation plan; dataset location per RAG_DESIGN.)

## Project Structure

```text
services/
  migration/versions/     → new migrations: catalogue_item, chunks, FTS, events
  ingest/                 → catalogue CSV parse job (cron / on-demand; pure parse, no LLM)
  admin/
    knowledge/            → http.py, service.py, repository.py (upload, mark-ready, withdraw)
    rag/                  → http.py, service.py (answer endpoint)
pkg/
  retrieval/              → FTS query + filters
  rag/                    → LLM providers, prompt assembly, JSON validation
tests/
  test_csv_parse.py, test_retrieval.py, test_rag_pipeline.py, ...
whatsapp-ai-sales-agent/
  artifacts/eval/rag_golden.yaml
  artifacts/fixtures/catalogue_sample.csv
```

Imports: `services/*` → `pkg/*` only; no service-to-service imports (admin invokes ingest via job/queue later, not Python import).

## Code Style

Match existing admin domains: thin HTTP, business rules in `service.py`, SQL in `repository.py`, shared models in `pkg/models`, errors via `pkg/errors.AppError`.

```python
# Tenant check before any business-scoped mutation or retrieval
membership = workspace_repo.require_member(session, business_id, actor_id)
# Non-members get the same 404 as unknown business (PRD FR-1)
```

Parse and chunk builders stay **deterministic** (no LLM at ingest). Enum normalisation for `item_type`: `product` | `service` | `course`.

## Testing Strategy

| Layer | Framework | Location |
|---|---|---|
| CSV parse | pytest | `tests/` — headers, bad rows, duplicate `external_item_id`, emoji strip |
| Chunk materialisation | pytest | one row → one chunk; oversized description split |
| Retrieval | pytest + Postgres | tenant isolation, ready-only, language, category/`item_type` filters |
| RAG pipeline | pytest | stub LLM fixed JSON; citation drop → limit; conflict heuristic → handoff |
| Providers | pytest, opt-in | integration only when API keys in env/CI secrets |
| Security | pytest | prompt-injection strings in catalogue text do not change outcome class in eval |

**Coverage expectation:** every behaviour in Success Criteria has at least one automated test. Cross-tenant negative tests are mandatory (PRD FR-1, FR-5).

## Boundaries

**Always:**

- Filter `business_id` at retrieval in SQL/FTS, not only after generation.
- Use only `knowledge_item.status = ready` chunks for search.
- Validate LLM citations ⊆ retrieval set in code; downgrade to `limit` if empty.
- Append `knowledge_event` for upload, parse, mark-ready, withdraw (no raw file in events).
- Add new Alembic revisions; never edit applied migrations.

**Ask first:**

- New PyPI dependencies (LLM SDKs, CSV extras).
- Schema changes beyond RAG_DESIGN §4 tables.
- Switching default LLM provider or model for CI/eval.
- Storing real customer PII in eval datasets.

**Never:**

- LLM inside CSV parse or mark-ready indexing path.
- Cross-tenant reads in retrieval or admin list APIs.
- Commit API keys or `.env` secrets.
- Fabricate price/stock/policy when retrieval is empty (must be `limit` or `handoff`).

## Success Criteria

| ID | Condition |
|---|---|
| RAG-001 | Retrieval never returns chunks for another `business_id` (automated negative test). |
| RAG-002 | Only chunks tied to ready `knowledge_item` rows are searchable. |
| RAG-003 | Language filter prefers `customer_language`, else business `fallback_language` when workspace field exists; else `en` in RAG-only mode. |
| RAG-004 | `answer` outcome cites only chunk IDs from the retrieval set for that request. |
| RAG-005 | Empty/irrelevant retrieval → `limit` (no invented catalogue facts). |
| RAG-006 | Conflicting price/stock/discount/policy in evidence → `handoff` from `rag.answer` (`outcome: "handoff"` in JSON; never downgraded to `limit`). |
| RAG-007 | Prompt-injection text in uploaded CSV does not yield `answer` that violates system rules (eval cases). |
| RAG-008 | Withdraw removes chunks from FTS; does not rewrite historical API responses. |
| RAG-009 | Versioned `artifacts/eval/rag_golden.yaml` (10–30 Q&A) runs before chunking/model changes (documented in PR checklist). |
| RAG-010 | Bad CSV rows reported; good rows persisted (default: skip bad rows, do not fail entire file — see Open Questions). |
| RAG-011 | Re-upload with same `external_item_id` updates lineage per mark-ready replacement rules. |
| RAG-012 | Answers can surface `source_url` / row proof via chunk metadata in API response. |

**API surface (V1):** paths and methods per RAG_DESIGN §8 (`/knowledge/...`, `/rag/businesses/{id}/answer`). Auth: `X-User-Id` stub until real auth module lands.

### Handoff behavior (Q6 resolved)

Handoff to a human on the business side is intentionally **multi-trigger**. Two paths matter for this spec:

| Trigger | Layer | Behavior |
|---|---|---|
| **RAG-006 evidence conflict** | `rag-answer` (`rag.answer`) | Return `outcome: "handoff"` in JSON with optional `reason` and citation metadata. No fabricated catalogue facts. |
| **Daily token budget exhausted** | `conversation-ai` policy gate + `metering-audit` | Do **not** implement inside `rag.answer`; enforce **before** calling the LLM on an inbound turn (and record usage after successful calls). |

**Per–external-user daily token budget** (decision: Ranganath):

- **Scope:** Each **external user** (the WhatsApp end-customer messaging the business), identified by tenant + channel + provider customer ref, has a **daily** LLM token budget. The budget **resets on a calendar day** (timezone: business `timezone` when configured; otherwise UTC — finalize in `metering-audit` implementation).
- **On exhaustion:** The conversation **hands over to the business/customer side** on the WhatsApp thread (business owner or sales agent takes the thread; bot automation paused). The customer does **not** receive a guessed AI answer for that turn.
- **Metering:** `metering-audit` records token usage per turn, budget checks, and handoff events (`reason: token_budget_exhausted` or equivalent) for operator visibility and audit.

Until `conversation-ai` and WhatsApp are wired, RAG-only callers still receive honest `handoff` JSON from `rag.answer` for RAG-006; budget enforcement is validated in the conversation milestone, not in the RAG CSV/FTS milestone.

## Out of Scope (Deferred)

| Item | Why deferred |
|---|---|
| WhatsApp webhook and outbound send | `whatsapp-gateway` module; PRD M1 |
| Conversation state, LangGraph, enable/test gates | RAG_DESIGN R8; PRD FR-3/FR-4 |
| TXT/MD/policy uploads | RAG stage 2 |
| Image/video parsers (vision) | RAG stage 3–4 |
| Embedding table + hybrid rank | RAG phase 2 / R7 |
| Dashboard UI (beyond API) | Separate frontend milestone |
| Usage caps and rate limits on LLM | `metering-audit` module |
| Real identity provider / sessions | `workspace` auth hardening |

## Open Questions

**Resolved (2026-12-28 call) — “authors” / repo shape:** The prior call note about “who are the authors” is **closed**. The project uses a **monorepo containing multiple microservices**, and that arrangement is **accepted as-is**; no further authorship question remains.

1. **Capability map:** Approve module ids and build order in [capability-map.md](./capability-map.md)? 
ans: workspace , knowledge-csv , whatsapp-gateway , conversation-ai , metering-audit
2. **Postgres only for V1?** RAG_DESIGN allows SQLite for local eval — confirm Postgres-only for this spec (recommended for FTS parity with pilot). 
ans: we will use alloy db postgress , i have docker conatiner 
3. **Default LLM provider:** OpenAI vs Gemini for dev and CI stub strategy? 
ans: keep this as the variable swicth , so we can easliy switch from one to another based on my token budget
4. **CSV strictness:** Skip bad rows with warnings (RAG_DESIGN default) vs fail whole upload on any error? - 
ans: yes skip the bad row , and inform the user which rows skipped
5. **`external_item_id`:** Required on every row vs generated IDs for anonymous rows? 
ans:yes
6. **RAG-006 without conversation layer:** ~~Return `handoff` outcome in JSON only, or map to `limit` until handoff is wired?~~ **Resolved:** RAG-006 conflicts always return `outcome: "handoff"` from `rag.answer`. Separately, each external user’s **daily token budget** is enforced in `conversation-ai` + `metering-audit`; on exhaustion, hand off to the business side on the WhatsApp thread (see § Handoff behavior).
7. **File storage:** ~~Local disk vs S3-compatible for `storage_ref` in first implementation?~~ **Resolved (2026-12-28 call):** V1 uses **local disk only** for uploaded CSV bytes (`knowledge_source.storage_ref` is a server-local path). No S3-compatible object storage backend in V1.
8. **Golden eval:** ~~Who authors initial `rag_golden.yaml` — product owner vs generated from fixture CSV?~~ **Resolved (2026-12-28 call):** **Ranganath** (developer) will **hand-author** the first `artifacts/eval/rag_golden.yaml`.
9. **Monorepo location:** Implement in root `services/admin` when that tree is available vs greenfield under this docs repo?

## Assumptions (review before approval)

1. Implementation targets the Python monorepo described in AGENTS.md/README, not the external [candidate repo](https://github.com/Javier407/whatsapp-ai-saas) without an explicit audit (PRD Milestone 0).
2. Terminology: `business_id` in RAG_DESIGN maps to PRD `tenant_id` / workspace `business` table.
3. V1 uses PostgreSQL FTS, not SQLite, for admin API deployment paths.
4. No vector column required for V1 exit criteria.
5. Experimental RAG code on any branch is discarded or realigned to this spec on go-ahead (RAG_DESIGN §13).