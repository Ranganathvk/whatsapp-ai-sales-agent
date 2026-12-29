# Tasks: RAG Core V1

| | |
|---|---|
| **Plan** | [plan.md](./plan.md) |
| **Spec** | [SPEC-rag-v1.md](../spec/SPEC-rag-v1.md) |
| **Design** | [RAG_DESIGN.md](../docs/RAG_DESIGN.md) |
| **Definition of done** | [.agents/skills/planning-and-task-breakdown/references/shared/definition-of-done.md](../.agents/skills/planning-and-task-breakdown/references/shared/definition-of-done.md) |

A task is complete when its acceptance criteria are met **and** the standing definition of done applies. Before checkoff, run `uv run python tasks/verify --task <n>` and read the layer report (see **Verification** on each task).

## Progress

| Phase | Tasks | Done |
|-------|-------|------|
| Foundation | 1–3 | 3 / 3 |
| Ingest core | 4–7 | 4 / 4 |
| Admin ↔ Ingest | 8–13 | 6 / 6 |
| Index | 14–15 | 0 / 2 |
| Search & RAG | 16–19 | 0 / 4 |
| Hardening | 20–22 | 0 / 3 |

**Layout:** Parse/chunk text stay pure in `services/ingest` (Task 4). Task 7 keeps synchronous `upload_catalogue_csv` for tests; Tasks 8–13 split **store + job** (Admin) from **process from `storage_ref`** (Ingest). User-facing knowledge HTTP moves to `services/admin`; ingest exposes internal **process job** only.

## Implementation order

```text
1 → 2 → 3 → [CP Foundation]
4 ∥ 5 → 6 → 7 → [CP Ingest core]
8 → 9 → 10 → 11 → 12 → 13 → [CP Admin–Ingest]
14 → 15 → 16 → [CP Search]
17 → 18 → 19
20 → 21 → 22 → [CP Complete]
```

(`4` and `5` may run in parallel after Task 3.)

---

## Phase: Foundation

### Task 1: Monorepo dev stack & test harness

**Description:** Ensure repo-root monorepo matches AGENTS.md: `uv` project, `docker-compose.yml` (Postgres), `services/migration`, `services/admin` with `workspace` domain and `X-User-Id` stub, `pkg/db`, `TEST_DATABASE_URL` pytest skip/factory pattern. If tree is absent, scaffold minimal runnable admin + migration job.

| | |
|---|---|
| **Dependencies** | None |
| **Scope** | Large (8+) — bootstrap only |

**Acceptance criteria**

- [x] `docker compose up --build` brings Postgres + migration + admin on :8000
- [x] `uv run pytest` runs (may skip DB tests without `TEST_DATABASE_URL`)
- [x] Workspace membership helper returns 404 for non-members on a sample business route

**Verification**

- [x] `uv run pytest`
- [x] `docker compose up --build` (smoke: `GET /health` or equivalent)
- [x] Manual: create business + member fixture in test or script

**Files likely touched:** `pyproject.toml`, `docker-compose.yml`, `services/admin/**`, `services/migration/**`, `pkg/**`, `tests/conftest.py`

---

### Task 2: Alembic migration — catalogue + chunks + FTS

**Description:** Add forward migration for `catalogue_item`, `knowledge_event`, extend `knowledge_item` / `knowledge_source` as needed, `knowledge_chunk` with `tsvector` generated column or side table, indexes for `business_id` + ready lifecycle. No embedding table.

| | |
|---|---|
| **Dependencies** | Task 1 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] `upgrade` / `downgrade` work on empty and migrated DB
- [x] Migration test passes with `TEST_DATABASE_URL`
- [x] Schema matches RAG_DESIGN §4.2–4.3 field names

**Verification**

- [x] `uv run python -m services.migration.main upgrade`
- [x] `uv run pytest` (migration tests)

**Files likely touched:** `services/migration/versions/0003_*.py`, migration tests

---

### Task 3: Shared models & enums for knowledge/RAG API

**Description:** Pydantic models and enums in `pkg/models` for catalogue rows, parse report, knowledge item status, RAG answer request/response (`outcome`, citations metadata including `source_url`).

| | |
|---|---|
| **Dependencies** | Task 2 |
| **Scope** | Small (1–2 files) |

**Acceptance criteria**

- [x] API shapes align with RAG_DESIGN §8 and §7.2
- [x] `item_type` enum normalisation documented in model validators or ingest contract

**Verification**

- [x] Unit tests for model validation (invalid outcome rejected if applicable)
- [x] `uv run pytest`

**Files likely touched:** `pkg/models/knowledge.py`, `pkg/models/rag.py`, tests

---

### Checkpoint: Foundation (after Tasks 1–3)

- [x] Migrations apply cleanly on docker Postgres
- [x] Admin starts; workspace isolation test passes
- [x] Human review before ingest work

---

## Phase: Ingest core

### Task 4: CSV parser & chunk text builder (`services/ingest`)

**Description:** Pure functions: header validation (§4.3 columns + aliases), row parse with trim, emoji/hashtag strip on description, `item_type` normalise, duplicate `external_item_id` within file → row error, skip-invalid-rows aggregate report. Deterministic chunk template + description-only split when > ~900 chars.

| | |
|---|---|
| **Dependencies** | Task 3 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] RAG-010 behaviour: bad rows skipped, listed in report; good rows returned
- [x] `external_item_id` required (resolved Q5)
- [x] Tests: header mismatch, bad `item_type`, duplicates, emoji strip, oversized description split

**Verification**

- [x] `uv run pytest tests/ingest/`
- [x] No DB or LLM imports in `services/ingest` parse/chunk modules

**Files likely touched:** `services/ingest/csv.py`, `services/ingest/chunk_text.py`, `services/ingest/main.py`, `tests/ingest/**`

---

### Task 5: Local disk upload storage helper

**Description:** Configurable upload directory; write CSV with content hash; return `storage_ref` path; safe join prevents path traversal.

| | |
|---|---|
| **Dependencies** | Task 1 |
| **Scope** | Small (1–2 files) |

**Acceptance criteria**

- [x] Files persist under upload root with stable naming or UUID dirs
- [x] Hash computed for dedup metadata on `knowledge_source`

**Verification**

- [x] Unit tests with tmp_path
- [x] `uv run pytest`

**Files likely touched:** `pkg/storage/local.py`, `pkg/config`, tests

---

### Task 6: Knowledge repository (catalogue, events, chunks)

**Description:** SQL in `pkg/db/knowledge_repository.py` for `catalogue_item` CRUD, append-only `knowledge_event`, chunk insert/delete; rely on generated `search_vector` on `knowledge_chunk` (no separate FTS table).

| | |
|---|---|
| **Dependencies** | Tasks 2, 3 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] All queries scoped by `business_id` / `knowledge_item_id`
- [x] No cross-tenant joins without `business_id` predicate

**Verification**

- [x] `uv run pytest tests/ingest/test_knowledge_repository.py` with `TEST_DATABASE_URL`

**Files likely touched:** `pkg/db/knowledge_repository.py`, `tests/ingest/test_knowledge_repository.py`

---

### Task 7: Upload + parse service (skip bad rows, report)

**Description:** `service.py`: membership check (or caller-supplied tenant context), create draft `knowledge_item` + `knowledge_source`, save file (Task 5), run ingest (Task 4), persist `catalogue_item` rows, emit parse events, set `extraction_status`.

| | |
|---|---|
| **Dependencies** | Tasks 4, 5, 6 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] One CSV upload = one `knowledge_item` kind=catalogue
- [x] Parse report API-ready (counts, errors with row numbers)

**Verification**

- [x] Service tests with DB + fixture CSV bytes
- [x] `uv run pytest`

**Files likely touched:** `services/ingest/service.py`, tests

---

### Checkpoint: Ingest core (after Tasks 4–7)

- [x] Service tests parse fixture CSV into DB rows
- [x] Human review before admin–ingest split

---

## Phase: Admin ↔ Ingest (claim check + job table)

### Task 8: Migration — `ingest_job` table

**Description:** Add `ingest_job` (or equivalent) linked to `knowledge_item_id` / `business_id`: `status` (`pending` | `processing` | `succeeded` | `failed`), `storage_ref`, `attempt_count`, `last_error`, timestamps. Indexes for worker claim by `status`. Repository helpers in `pkg/db`.

| | |
|---|---|
| **Dependencies** | Task 2 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] `upgrade` / `downgrade` work; migration test passes
- [x] Repo can insert pending job and transition status idempotently

**Verification**

- [x] `uv run python -m services.migration.main upgrade`
- [x] `uv run pytest` (migration + repo tests)

**Files likely touched:** `services/migration/versions/0004_ingest_job.py`, `pkg/db/ingest_job_repository.py`, tests

---

### Task 9: Split upload orchestration — stage vs process

**Description:** Refactor `services/ingest/service.py`: **`stage_catalogue_upload`** — membership, stream/store bytes (Task 5), create draft `knowledge_item` + `knowledge_source` + `ingest_job` pending (no parse). **`process_ingest_job`** — load bytes from `storage_ref`, run Task 4 parse, persist `catalogue_item`, events, `extraction_status`, finalize job. Keep `upload_catalogue_csv` as thin wrapper or test helper calling both steps.

| | |
|---|---|
| **Dependencies** | Tasks 7, 8 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] Stage-only leaves item draft with file on disk and job `pending`
- [x] Process-only matches Task 7 parse/report behaviour for same bytes
- [x] Double process same job is safe (no duplicate catalogue rows or clear failed state)

**Verification**

- [x] `uv run pytest tests/ingest/test_upload_service.py` (updated)
- [x] `uv run pytest`

**Files likely touched:** `services/ingest/service.py`, tests

---

### Task 10: `services/admin` scaffold + shared upload volume

**Description:** FastAPI app under `services/admin` (workspace stub + health). Docker Compose: `admin` on :8000, `ingest` on :8001, shared `upload-data` volume for `UPLOAD_ROOT`, both depend on migration. Config: `INGEST_BASE_URL`, `INGEST_INTERNAL_TOKEN`, `DATABASE_URL`, upload limits.

| | |
|---|---|
| **Dependencies** | Task 1, Task 8 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] `docker compose up --build` starts postgres, migration, admin, ingest
- [x] Both services see same upload directory path
- [x] Membership 404 pattern available to admin routes (`X-User-Id` stub until real auth)

**Verification**

- [x] `docker compose up --build` smoke
- [x] `uv run pytest` (admin health / workspace test if present)

**Files likely touched:** `services/admin/**`, `services/ingest/app.py` or `http.py` shell, `docker-compose.yml`, `pkg/config`

---

### Task 11: Admin upload — store, job row, trigger ingest

**Description:** `POST /knowledge/businesses/{id}/upload` on **admin**: multipart CSV, membership check, call **`stage_catalogue_upload`**, then HTTP `POST {INGEST_BASE_URL}/internal/jobs/{job_id}/process` with internal auth header (no file in body). Return **202** + `knowledge_item_id` + `job_id`. On ingest unreachable, job stays `pending` or `failed` with error recorded (test both).

| | |
|---|---|
| **Dependencies** | Tasks 9, 10 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] Large catalogue upload stores CSV on disk; ingest trigger HTTP body is JSON only (no CSV bytes in the request)
- [x] Member catalogue upload returns 202 and ingest job reaches succeeded with parse complete (happy path)
- [x] Non-member catalogue upload returns 404

**Verification**

- [x] API test: admin TestClient + ingest TestClient (or compose integration)
- [x] `uv run pytest`

**Files likely touched:** `services/admin/knowledge/http.py`, `services/admin/knowledge/service.py`, `pkg/http` ingest client helper, tests

---

### Task 12: Ingest internal API — process job

**Description:** `POST /internal/jobs/{job_id}/process` on **ingest**: validate internal token, claim job (`processing`), run **`process_ingest_job`**, return job status + parse summary. No membership check (trust job row tenant scope). Wrong/missing token → 401.

| | |
|---|---|
| **Dependencies** | Tasks 9, 10 |
| **Scope** | Small (1–2 files) |

**Acceptance criteria**

- [x] Valid token + pending job runs parse and returns 200 with summary
- [x] Unknown job → 404; bad token → 401
- [x] Re-post completed job → idempotent 200 or 409 per chosen contract (document in test)

**Verification**

- [x] `uv run pytest tests/ingest/test_process_job_http.py` (or equivalent)
- [x] `uv run pytest`

**Files likely touched:** `services/ingest/http.py`, `services/ingest/app.py`, tests

---

### Task 13: Admin knowledge read APIs

**Description:** On **admin**, RAG_DESIGN §8 read routes: `GET /knowledge/items/{id}/parse-report`, `GET /knowledge/items/{id}/catalogue-items` (pagination), `GET /knowledge/businesses/{id}/items`. Membership on business-scoped routes; item routes verify item belongs to business member can access.

| | |
|---|---|
| **Dependencies** | Task 11 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [x] All four read endpoints + upload (Task 11) match expected status codes
- [x] Non-member gets 404 on business-scoped routes

**Verification**

- [x] API tests via TestClient + Postgres
- [x] `uv run pytest`

**Files likely touched:** `services/admin/knowledge/http.py`, tests

---

### Checkpoint: Admin ↔ Ingest (after Tasks 8–13)

- [x] Upload sample CSV via **admin** → parse report via admin → catalogue-items lists data
- [x] CSV never sent admin→ingest in request body
- [x] Tests pass
- [ ] Human review before indexing

**Manual verification (local admin + Docker backing services)**

Typical setup: `docker compose up -d` for Postgres (and migrate) + **ingest** on `:8001`; stop the compose **admin** container; run admin in a visible terminal with `uv run python -m services.admin.main` on `:8000` (see `AGENTS.md` / `.env.example` for `DATABASE_URL`, `INGEST_BASE_URL`, `INGEST_INTERNAL_TOKEN`).

| Expect | Notes |
|--------|--------|
| **Pass** | `GET http://127.0.0.1:8000/health` → ok; OpenAPI at `/docs`; knowledge **read** routes (`GET …/businesses/{id}/items`, `GET …/items/{id}/parse-report`, `GET …/items/{id}/catalogue-items`) against Docker Postgres when data already exists; admin logs visible in the PowerShell window. |
| **Pass (upload E2E)** | With compose bind-mount `./uploads:/uploads` on **ingest** (and compose **admin**), a host-run admin with `UPLOAD_ROOT=uploads` stages CSV under the repo `uploads/` tree; ingest reads the same `storage_ref` at `/uploads/…` inside the container. |
| **Open assumption** | Reviewer may believe the full CSV upload flow already works on their machine; treat that as **unconfirmed** until demonstrated during this human review (confirm or correct before Task 14 indexing work). |

**Catalogue CSV write semantics (decided)**

- **Upsert only:** each upload parse **creates or updates** `catalogue_item` rows matched by `(business_id, knowledge_item_id, external_item_id)` via `KnowledgeRepository.insert_catalogue_items` (`ON CONFLICT` update). Rows **not** present in the CSV are **not** deleted.
- **Removal is out of band:** dropping a line from a later CSV does **not** remove the DB row. Manual removal: `DELETE /knowledge/businesses/{business_id}/catalogue-items/{catalogue_item_id}` (catalogue row only; parent `knowledge_item` unchanged). Broader withdraw/deindex semantics remain for later tasks.

---

## Phase: Index

### Task 14: Mark-ready — materialize chunks + FTS index

**Description:** Transaction: supersede prior ready lineage per RAG_DESIGN §4.4; one chunk per `catalogue_item`; set item ready; `knowledge_event`; RAG-011 update semantics on re-upload + mark-ready.

| | |
|---|---|
| **Dependencies** | Tasks 6, 7 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [ ] RAG-002: draft-only chunks not searchable
- [ ] RAG-011: replacement rules covered by test
- [ ] Chunk text matches ingest template

**Verification**

- [ ] Integration test: parse → mark-ready → chunk count = catalogue row count
- [ ] `uv run pytest`

**Files likely touched:** `services/ingest/service.py`, `services/ingest/repository.py`, tests

---

### Task 15: Withdraw — deindex + audit

**Description:** Remove chunks for item; status withdrawn; audit event; catalogue rows retained per spec.

| | |
|---|---|
| **Dependencies** | Task 14 |
| **Scope** | Small (1–2 files) |

**Acceptance criteria**

- [ ] RAG-008: withdrawn source not in retrieval
- [ ] Prior answer API responses not mutated (test only deindex effect on new retrieval)

**Verification**

- [ ] Integration test mark-ready → withdraw → retrieval empty
- [ ] `uv run pytest`

**Files likely touched:** `services/ingest/service.py`, tests

---

## Phase: Search & RAG

### Task 16: Retrieval package (`pkg/retrieval`)

**Description:** FTS query: tokenise question, `business_id` filter, ready-only join, language tags (customer + fallback + default `en`), optional `category`/`item_type` filters, `ts_rank` ordering; zero-hit optional top-N fallback for LLM limit path.

| | |
|---|---|
| **Dependencies** | Task 14 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [ ] RAG-001 cross-tenant negative test
- [ ] RAG-002 ready-only
- [ ] RAG-003 language filter tests

**Verification**

- [ ] `uv run pytest tests/test_retrieval.py` with Postgres fixtures

**Files likely touched:** `pkg/retrieval/search.py`, tests

---

### Checkpoint: Search (after Tasks 14–16)

- [ ] Mark-ready fixture data returns ranked chunks for product name query
- [ ] Withdraw clears results
- [ ] Human review before LLM wiring

---

### Task 17: RAG core — prompt, validation, conflict heuristic

**Description:** Assemble evidence blocks; system rules per RAG_DESIGN §7.3; post-LLM citation ⊆ retrieval (else `limit`); pre-LLM price conflict → `handoff` (RAG-006); injectable stub `complete_json` for tests.

| | |
|---|---|
| **Dependencies** | Task 16 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [ ] RAG-004, RAG-005, RAG-006 covered with stub LLM
- [ ] RAG-012 citation payload includes chunk metadata for `source_url`

**Verification**

- [ ] `uv run pytest tests/test_rag_pipeline.py`

**Files likely touched:** `pkg/rag/pipeline.py`, `pkg/rag/prompt.py`, tests

---

### Task 18: LLM providers (OpenAI + Gemini switch)

**Description:** `pkg/rag/providers.py`: env-based `RAG_LLM_PROVIDER`, JSON mode, errors mapped to `AppError`; opt-in integration tests marked `integration`.

| | |
|---|---|
| **Dependencies** | Task 17 |
| **Scope** | Medium (3–5 files) — **ask first** before new dependencies |

**Acceptance criteria**

- [ ] Stub/switch works in unit tests without API keys
- [ ] Document env vars in `.env.example`

**Verification**

- [ ] `uv run pytest` (unit only)
- [ ] Optional: `uv run pytest -m integration` with keys locally

**Files likely touched:** `pkg/rag/providers.py`, `pyproject.toml`, `.env.example`, tests

---

### Task 19: `POST /rag/businesses/{id}/answer`

**Description:** Membership check, call retrieval + pipeline + provider; return JSON outcome; log tenant/id/outcome not full PII.

| | |
|---|---|
| **Dependencies** | Tasks 17, 18 |
| **Scope** | Small (1–2 files) |

**Acceptance criteria**

- [ ] Endpoint matches SPEC API surface
- [ ] Non-member 404

**Verification**

- [ ] API test with stub provider and seeded chunks
- [ ] `uv run pytest`

**Files likely touched:** `services/admin/rag/http.py`, `service.py`, app entry, tests (or ingest app if admin not present)

---

## Phase: Hardening

### Task 20: Cross-tenant & lifecycle integration tests

**Description:** End-to-end tests: two businesses, upload/mark-ready/answer isolation; prompt-injection row in CSV (RAG-007) with stub LLM asserting outcome class; full HTTP flow via **admin** upload.

| | |
|---|---|
| **Dependencies** | Tasks 13, 15, 19 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [ ] RAG-001, RAG-007 integration coverage
- [ ] One test documents E2E path from upload to answer

**Verification**

- [ ] `uv run pytest` with `TEST_DATABASE_URL`

**Files likely touched:** `tests/test_rag_e2e.py`

---

### Task 21: Fixture CSV, golden eval YAML, eval runner

**Description:** Add `artifacts/fixtures/catalogue_sample.csv`; Ranganath-authored `artifacts/eval/rag_golden.yaml` (10–30 cases); `scripts/eval_rag.py` loading dataset against running API or in-process app (outcome class + keyword citations).

| | |
|---|---|
| **Dependencies** | Task 19 |
| **Scope** | Medium (3–5 files) |

**Acceptance criteria**

- [ ] RAG-009: script documented in plan/README; golden file versioned
- [ ] Eval runs against stub or local stack without secrets

**Verification**

- [ ] `uv run python scripts/eval_rag.py --dataset artifacts/eval/rag_golden.yaml`
- [ ] Manual: review golden file coverage

**Files likely touched:** `artifacts/**`, `scripts/eval_rag.py`, README snippet

---

### Task 22: E2E checkpoint & README touch-up

**Description:** Document happy path in README: compose up, migrate, upload CSV via admin, mark-ready, curl answer. Confirm SPEC success criteria checklist.

| | |
|---|---|
| **Dependencies** | Task 21 |
| **Scope** | Small (1 file) |

**Acceptance criteria**

- [ ] Reproducible steps for a new developer
- [ ] No secrets in docs

**Verification**

- [ ] Manual dry-run following README
- [ ] `uv run pytest` green

**Files likely touched:** `README.md`

---

### Checkpoint: RAG vertical complete (after Tasks 20–22)

- [ ] All RAG-001–RAG-012 mapped to tests or eval (budget handoff explicitly out of scope)
- [ ] `docker compose up --build` + full CSV → answer flow works
- [ ] Human sign-off before starting deferred modules (WhatsApp, conversation-ai, metering)
- [ ] Ready for incremental implementation (/implement per task)