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
| `services/ingest` (job), `pkg/retrieval`, `pkg/rag` + `services/admin/knowledge`, `services/admin/rag` | RAG_DESIGN boundaries; `services/*` → `pkg` only |
| LLM stub in default CI tests; provider integration opt-in | No keys required for `pytest`; real providers via env |
| Extend existing `0001_workspace` / `0002_knowledge` if present; else add migrations in order | AGENTS.md migration rules; new revision `0003_catalogue_rag` (id may shift) |
| Artifacts under `whatsapp-ai-sales-agent/artifacts/` | SPEC paths for fixture CSV and `rag_golden.yaml` |

## Dependency graph

```text
Monorepo + Postgres + workspace (membership)
    │
    ├── Migration: catalogue_item, chunks, FTS, knowledge_event
    │
    ├── services/ingest (CSV parse job, chunk template)
    │       │
    │       └── knowledge service (upload, parse, mark-ready, withdraw)
    │               │
    │               └── knowledge HTTP routes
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
| 7 | Upload + parse service (skip bad rows, report) | Ingest |
| 8 | Knowledge HTTP: upload, parse-report, catalogue-items, list | Ingest |
| 9 | Mark-ready: materialize chunks + FTS index | Index |
| 10 | Withdraw: deindex + audit | Index |
| 11 | Retrieval package (`pkg/retrieval`) | RAG |
| 12 | RAG core: prompt, validation, conflict heuristic | RAG |
| 13 | LLM providers (OpenAI + Gemini switch) | RAG |
| 14 | `POST /rag/businesses/{id}/answer` | RAG |
| 15 | Cross-tenant & lifecycle integration tests | Hardening |
| 16 | Fixture CSV, golden eval YAML, eval runner | Hardening |
| 17 | E2E checkpoint & README touch-up | Hardening |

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

## Parallelization

- **Sequential:** Tasks 1→2→3; 6 depends on 2+3; 7–10 sequential; 11 after 9; 12–14 sequential; 15–17 last.
- **Parallel after Task 4:** Task 5 (storage) can run beside Task 6 if migration done.
- **Parallel after Task 11:** Task 12 unit tests can start while Task 13 provider wiring proceeds (same owner coordination on `pkg/rag`).

## Verification commands (throughout)

```shell
uv sync --extra dev
uv run python -m services.migration.main upgrade
uv run pytest
docker compose up --build
# After Task 16:
uv run python scripts/eval_rag.py --dataset whatsapp-ai-sales-agent/artifacts/eval/rag_golden.yaml
```