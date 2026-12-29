# Implementation Plan: RAG Core (CSV catalogue) — V1

**Source spec:** [whatsapp-ai-sales-agent/spec/SPEC-rag-v1.md](../whatsapp-ai-sales-agent/spec/SPEC-rag-v1.md)  
**Capability map:** [whatsapp-ai-sales-agent/spec/capability-map.md](../whatsapp-ai-sales-agent/spec/capability-map.md)  
**Design reference:** [whatsapp-ai-sales-agent/docs/RAG_DESIGN.md](../whatsapp-ai-sales-agent/docs/RAG_DESIGN.md)

## Overview

Ship the RAG vertical end-to-end in the Python monorepo: CSV upload (local disk) → parse to `catalogue_item` → mark-ready → Postgres FTS chunks → `POST /rag/businesses/{id}/answer` with citation-validated `answer` | `limit` | `handoff` (RAG-006), OpenAI/Gemini behind `RAG_LLM_PROVIDER`. Minimal `workspace` membership checks gate every business-scoped route. WhatsApp, conversation, metering, and leads stay deferred.

**Exit:** RAG-001–RAG-012 covered by automated tests; manual E2E via docker compose; golden eval file present (Ranganath-authored) with eval script documented.

## Architecture decisions

| Decision | Rationale |
|---|---|
| Postgres FTS (`tsvector` / `ts_rank`) on `knowledge_chunk` | SPEC V1; aligns with AlloyDB/Postgres docker target |
| CSV bytes on **local disk** only | Resolved Q7; `storage_ref` = server path under configurable upload root |
| **Claim check + job table** (Admin stores file; Ingest processes by `storage_ref`) | Large CSV never in HTTP body Admin→Ingest; v1 wakes Ingest via small **internal HTTP** call with `job_id` only (Rabbit/outbox later) |
| Shared Postgres + shared upload volume (compose) | Both services read `ingest_job`, `knowledge_*`; same `UPLOAD_ROOT` mount |
| `services/admin` — auth surface, upload + read APIs | User-facing `/knowledge/...`; membership + future real auth |
| `services/ingest` — worker API + parse job | `POST …/internal/jobs/{id}/process`; no public multipart upload in v1 split |
| `pkg/retrieval`, `pkg/rag` + `services/admin/rag` | RAG_DESIGN boundaries; `services/*` → `pkg` only |
| LLM stub in default CI tests; provider integration opt-in | No keys required for `pytest`; real providers via env |
| Extend existing `0001_workspace` / `0002_knowledge` if present; else add migrations in order | AGENTS.md migration rules; new revision `0003_catalogue_rag` (id may shift) |
| Artifacts under `whatsapp-ai-sales-agent/artifacts/` | SPEC paths for fixture CSV and `rag_golden.yaml` |

## Dependency graph

```text
Monorepo + Postgres + workspace (membership)
    │
    ├── Migration: catalogue_item, chunks, FTS, knowledge_event
    │
    ├── services/ingest (CSV parse, process-job from storage_ref)
    │       │
    │       └── internal process API (job_id → parse + persist)
    │
    ├── services/admin (auth, store CSV, enqueue job, trigger ingest)
    │       │
    │       └── knowledge HTTP (upload 202, parse-report, catalogue-items, list)
    │       │
    │       └── mark-ready, withdraw, rag /answer (later tasks)
    │
    ├── pkg/retrieval (FTS + filters)
    │       │
    │       └── pkg/rag (prompt, validate, providers)
    │               │
    │               └── rag HTTP /answer
    │
    └── Integration tests + golden eval
```

## Task list (index)

See [tasks/todo.md](./todo.md) for checkboxes and checkpoints.

| # | Title | Phase |
|---|--------|--------|
| 1 | Monorepo dev stack & test harness | Foundation |
| 2 | Alembic migration: catalogue + chunks + FTS | Foundation |
| 3 | Shared models & enums for knowledge/RAG API | Foundation |
| 4 | CSV parser & chunk text builder (`services/ingest`) | Ingest |
| 5 | Local disk upload storage helper | Ingest |
| 6 | Knowledge repository (catalogue, events, chunks) | Ingest |
| 7 | Upload + parse service (skip bad rows, report) | Ingest core |
| 8 | Migration + repo: `ingest_job` table | Admin–Ingest |
| 9 | Split parse path: store draft vs `process_ingest_job` | Admin–Ingest |
| 10 | `services/admin` scaffold + compose (shared upload volume) | Admin–Ingest |
| 11 | Admin upload: stream to storage, job row, HTTP trigger ingest | Admin–Ingest |
| 12 | Ingest internal API: process job from `storage_ref` | Admin–Ingest |
| 13 | Admin knowledge read APIs (parse-report, catalogue-items, list) | Admin–Ingest |
| 14 | Mark-ready: materialize chunks + FTS index | Index |
| 15 | Withdraw: deindex + audit | Index |
| 16 | Retrieval package (`pkg/retrieval`) | RAG |
| 17 | RAG core: prompt, validation, conflict heuristic | RAG |
| 18 | LLM providers (OpenAI + Gemini switch) | RAG |
| 19 | `POST /rag/businesses/{id}/answer` | RAG |
| 20 | Cross-tenant & lifecycle integration tests | Hardening |
| 21 | Fixture CSV, golden eval YAML, eval runner | Hardening |
| 22 | E2E checkpoint & README touch-up | Hardening |

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| `services/` tree missing in this checkout | Blocks implementation | Task 1: clone/sync full monorepo or scaffold per AGENTS.md; Q9 still open in spec |
| Existing `0002_knowledge` schema differs from RAG_DESIGN | Migration rework | Read applied migrations before `0003`; additive columns preferred |
| FTS ranking weak on short queries | Med | Golden eval early; tune weights in retrieval only after baseline tests |
| LLM non-determinism in CI | Low | Stub provider default; golden eval allows outcome-class assertions |
| AlloyDB vs local docker drift | Med | Use same Postgres major version in compose; FTS queries in integration tests |

## Open questions (planning only — spec unchanged)

- **Q9 (spec):** Confirm implementation root is repo-root `services/admin` when merging branches (assumed here).
- **Upload limits:** Max CSV rows/bytes — pick conservative defaults in Task 7 (e.g. 5 MB, 10k rows) unless product says otherwise.
- **`has_ready_knowledge` workspace flag:** Implement in mark-ready/withdraw if column exists in workspace schema; else defer signal to list API only.
- **Ingest internal auth:** Shared `INGEST_INTERNAL_TOKEN` (or mTLS) for v1; real service identity later.
- **Admin upload sync vs async:** v1 Admin may await ingest HTTP for simplicity in tests; production-friendly response is **202** + poll even if trigger is synchronous in dev.

## Parallelization

- **Sequential:** Tasks 1→2→3; 6 depends on 2+3; 7 done; **8→9→10→11→12→13** (admin–ingest split); 14–15 index; 16→19 RAG; 20–22 hardening.
- **Parallel after Task 4:** Task 5 (storage) beside Task 6 if migration done.
- **Parallel after Task 10:** Task 12 (ingest API) beside Task 11 if contract for `job_id` + internal auth is fixed first.
- **Parallel after Task 16:** Task 17 unit tests beside Task 18 provider wiring (coordinate on `pkg/rag`).

## Admin ↔ Ingest flow (v1)

```text
Client → Admin: multipart CSV (auth + membership)
Admin  → Blob:   stream write → storage_ref
Admin  → DB:     knowledge_item (draft) + knowledge_source + ingest_job (pending) [one txn]
Admin  → Ingest: POST /internal/jobs/{job_id}/process  (JSON only; shared secret header)
Ingest → Blob:   read storage_ref
Ingest → DB:     parse rows, catalogue_item, events, job succeeded/failed
Client → Admin: GET parse-report / catalogue-items (poll)
```

**Later (out of v1 tasks):** replace HTTP trigger with transactional outbox + Rabbit carrying `{job_id}`; ingest still claims job in DB for idempotency.

## Verification commands (throughout)

```shell
uv sync --extra dev
uv run python -m services.migration.main upgrade
uv run pytest
docker compose up --build
# After Task 16:
uv run python scripts/eval_rag.py --dataset whatsapp-ai-sales-agent/artifacts/eval/rag_golden.yaml
```