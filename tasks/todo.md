# Tasks: RAG Core V1

Plan: [plan.md](./plan.md) · Spec: [SPEC-rag-v1.md](../whatsapp-ai-sales-agent/spec/SPEC-rag-v1.md)

---

## Task 1: Monorepo dev stack & test harness

**Description:** Ensure repo-root monorepo matches AGENTS.md: `uv` project, `docker-compose.yml` (Postgres), `services/migration`, `services/admin` with `workspace` domain and `X-User-Id` stub, `pkg/db`, `TEST_DATABASE_URL` pytest skip/factory pattern. If tree is absent, scaffold minimal runnable admin + migration job.

**Acceptance criteria:**

- [x] `docker compose up --build` brings Postgres + migration + admin on :8000
- [x] `uv run pytest` runs (may skip DB tests without `TEST_DATABASE_URL`)
- [x] Workspace membership helper returns 404 for non-members on a sample business route

**Verification:**

- [x] `uv run pytest`
- [x] `docker compose up --build` (smoke: `GET /health` or equivalent)
- [x] Manual: create business + member fixture in test or script

**Dependencies:** None  
**Files likely touched:** `pyproject.toml`, `docker-compose.yml`, `services/admin/`**, `services/migration/**`, `pkg/**`, `tests/conftest.py`  
**Estimated scope:** Large (8+) — acceptable as bootstrap only

---

## Task 2: Alembic migration — catalogue + chunks + FTS

**Description:** Add forward migration for `catalogue_item`, `knowledge_event`, extend `knowledge_item` / `knowledge_source` as needed, `knowledge_chunk` with `tsvector` generated column or side table, indexes for `business_id` + ready lifecycle. No embedding table.

**Acceptance criteria:**

- [x] `upgrade` / `downgrade` work on empty and migrated DB
- [x] Migration test passes with `TEST_DATABASE_URL`
- [x] Schema matches RAG_DESIGN §4.2–4.3 field names

**Verification:**

- [x] `uv run python -m services.migration.main upgrade`
- [x] `uv run pytest` (migration tests)

**Dependencies:** Task 1  
**Files likely touched:** `0001_workspace.py`, `0002_knowledge.py`, `0003_*.py` (full chain on greenfield `main`), migration tests  
**Estimated scope:** Medium (3–5)

---

## Task 3: Shared models & enums for knowledge/RAG API

**Description:** Pydantic models and enums in `pkg/models` for catalogue rows, parse report, knowledge item status, RAG answer request/response (`outcome`, citations metadata including `source_url`).

**Acceptance criteria:**

- [x] API shapes align with RAG_DESIGN §8 and §7.2
- [x] `item_type` enum normalisation documented in model validators or ingest contract

**Verification:**

- [x] Unit tests for model validation (invalid outcome rejected if applicable)
- [x] `uv run pytest`

**Dependencies:** Task 2  
**Files likely touched:** `pkg/models/knowledge.py`, `pkg/models/rag.py`, tests  
**Estimated scope:** Small (1–2)

---

## Checkpoint: Foundation (after Tasks 1–3)

- [x] Migrations apply cleanly on docker Postgres
- [x] Admin starts; workspace isolation test passes
- [ ] Human review before ingest work

---

## Task 4: CSV parser & chunk text builder (`pkg/ingest`)

**Description:** Pure functions: header validation (§4.3 columns + aliases), row parse with trim, emoji/hashtag strip on description, `item_type` normalise, duplicate `external_item_id` within file → row error, skip-invalid-rows aggregate report. Deterministic chunk template + description-only split when > ~900 chars.

**Acceptance criteria:**

- [ ] RAG-010 behaviour: bad rows skipped, listed in report; good rows returned
- [ ] `external_item_id` required (resolved Q5)
- [ ] Tests: header mismatch, bad `item_type`, duplicates, emoji strip, oversized description split

**Verification:**

- [ ] `uv run pytest tests/test_csv_parse.py` (or equivalent)
- [ ] No DB or LLM imports in `pkg/ingest`

**Dependencies:** Task 3  
**Files likely touched:** `pkg/ingest/csv.py`, `pkg/ingest/chunk_text.py`, `tests/test_csv_parse.py`, `tests/test_chunk_text.py`  
**Estimated scope:** Medium (3–5)

---

## Task 5: Local disk upload storage helper

**Description:** Configurable upload directory; write CSV with content hash; return `storage_ref` path; safe join prevents path traversal.

**Acceptance criteria:**

- [ ] Files persist under upload root with stable naming or UUID dirs
- [ ] Hash computed for dedup metadata on `knowledge_source`

**Verification:**

- [ ] Unit tests with tmp_path
- [ ] `uv run pytest`

**Dependencies:** Task 1  
**Files likely touched:** `pkg/storage/local.py`, `pkg/config`, tests  
**Estimated scope:** Small (1–2)

---

## Task 6: Knowledge repository (catalogue, events, chunks)

**Description:** SQL in `services/admin/knowledge/repository.py` for `catalogue_item` CRUD, append-only `knowledge_event`, chunk insert/delete, FTS update helpers.

**Acceptance criteria:**

- [ ] All queries scoped by `business_id` / `knowledge_item_id`
- [ ] No cross-tenant joins without `business_id` predicate

**Verification:**

- [ ] Repository tests with Postgres (`TEST_DATABASE_URL`)

**Dependencies:** Tasks 2, 3  
**Files likely touched:** `services/admin/knowledge/repository.py`, `tests/test_knowledge_repository.py`  
**Estimated scope:** Medium (3–5)

---

## Task 7: Upload + parse service (skip bad rows, report)

**Description:** `service.py`: membership check, create draft `knowledge_item` + `knowledge_source`, save file (Task 5), run ingest (Task 4), persist `catalogue_item` rows, emit parse events, set `extraction_status`.

**Acceptance criteria:**

- [ ] One CSV upload = one `knowledge_item` kind=catalogue
- [ ] Parse report API-ready (counts, errors with row numbers)

**Verification:**

- [ ] Service tests with DB + fixture CSV bytes
- [ ] `uv run pytest`

**Dependencies:** Tasks 4, 5, 6  
**Files likely touched:** `services/admin/knowledge/service.py`, tests  
**Estimated scope:** Medium (3–5)

---

## Task 8: Knowledge HTTP — upload, parse-report, catalogue-items, list

**Description:** Routes per RAG_DESIGN §8 under `/knowledge/...`; wire Task 7; pagination on catalogue-items; tenant 404 for non-members.

**Acceptance criteria:**

- [ ] All five knowledge endpoints respond with correct status codes
- [ ] Non-member gets 404 on business-scoped routes

**Verification:**

- [ ] API tests via `httpx`/`TestClient` + Postgres
- [ ] `uv run pytest`

**Dependencies:** Task 7  
**Files likely touched:** `services/admin/knowledge/http.py`, `services/admin/app.py`, tests  
**Estimated scope:** Medium (3–5)

---

## Checkpoint: Ingest API (after Tasks 4–8)

- [ ] Upload sample CSV → parse report shows rows → catalogue-items lists data
- [ ] Tests pass
- [ ] Human review before indexing

---

## Task 9: Mark-ready — materialize chunks + FTS index

**Description:** Transaction: supersede prior ready lineage per RAG_DESIGN §4.4; one chunk per `catalogue_item`; build FTS; set item ready; `knowledge_event`; RAG-011 update semantics on re-upload + mark-ready.

**Acceptance criteria:**

- [ ] RAG-002: draft-only chunks not searchable
- [ ] RAG-011: replacement rules covered by test
- [ ] Chunk text matches ingest template

**Verification:**

- [ ] Integration test: parse → mark-ready → chunk count = catalogue row count
- [ ] `uv run pytest`

**Dependencies:** Tasks 6, 7  
**Files likely touched:** `services/admin/knowledge/service.py`, repository FTS helpers, tests  
**Estimated scope:** Medium (3–5)

---

## Task 10: Withdraw — deindex + audit

**Description:** Remove chunks/FTS for item; status withdrawn; audit event; catalogue rows retained per spec.

**Acceptance criteria:**

- [ ] RAG-008: withdrawn source not in retrieval
- [ ] Prior answer API responses not mutated (test only deindex effect on new retrieval)

**Verification:**

- [ ] Integration test mark-ready → withdraw → retrieval empty
- [ ] `uv run pytest`

**Dependencies:** Task 9  
**Files likely touched:** `services/admin/knowledge/service.py`, tests  
**Estimated scope:** Small (1–2)

---

## Task 11: Retrieval package (`pkg/retrieval`)

**Description:** FTS query: tokenise question, `business_id` filter, ready-only join, language tags (customer + fallback + default `en`), optional `category`/`item_type` filters, `ts_rank` ordering; zero-hit optional top-N fallback for LLM limit path.

**Acceptance criteria:**

- [ ] RAG-001 cross-tenant negative test
- [ ] RAG-002 ready-only
- [ ] RAG-003 language filter tests

**Verification:**

- [ ] `uv run pytest tests/test_retrieval.py` with Postgres fixtures

**Dependencies:** Task 9  
**Files likely touched:** `pkg/retrieval/search.py`, tests  
**Estimated scope:** Medium (3–5)

---

## Checkpoint: Search (after Tasks 9–11)

- [ ] Mark-ready fixture data returns ranked chunks for product name query
- [ ] Withdraw clears results
- [ ] Human review before LLM wiring

---

## Task 12: RAG core — prompt, validation, conflict heuristic

**Description:** Assemble evidence blocks; system rules per RAG_DESIGN §7.3; post-LLM citation ⊆ retrieval (else `limit`); pre-LLM price conflict → `handoff` (RAG-006); injectable stub `complete_json` for tests.

**Acceptance criteria:**

- [ ] RAG-004, RAG-005, RAG-006 covered with stub LLM
- [ ] RAG-012 citation payload includes chunk metadata for `source_url`

**Verification:**

- [ ] `uv run pytest tests/test_rag_pipeline.py`

**Dependencies:** Task 11  
**Files likely touched:** `pkg/rag/pipeline.py`, `pkg/rag/prompt.py`, tests  
**Estimated scope:** Medium (3–5)

---

## Task 13: LLM providers (OpenAI + Gemini switch)

**Description:** `pkg/rag/providers.py`: env-based `RAG_LLM_PROVIDER`, JSON mode, errors mapped to `AppError`; opt-in integration tests marked `integration`.

**Acceptance criteria:**

- [ ] Stub/switch works in unit tests without API keys
- [ ] Document env vars in `.env.example`

**Verification:**

- [ ] `uv run pytest` (unit only)
- [ ] Optional: `uv run pytest -m integration` with keys locally

**Dependencies:** Task 12  
**Files likely touched:** `pkg/rag/providers.py`, `pyproject.toml`, `.env.example`, tests  
**Estimated scope:** Medium (3–5) — **ask first** before new dependencies

---

## Task 14: `POST /rag/businesses/{id}/answer`

**Description:** `services/admin/rag/`: membership check, call retrieval + pipeline + provider; return JSON outcome; log tenant/id/outcome not full PII.

**Acceptance criteria:**

- [ ] Endpoint matches SPEC API surface
- [ ] Non-member 404

**Verification:**

- [ ] API test with stub provider and seeded chunks
- [ ] `uv run pytest`

**Dependencies:** Tasks 12, 13  
**Files likely touched:** `services/admin/rag/http.py`, `service.py`, `app.py`, tests  
**Estimated scope:** Small (1–2)

---

## Task 15: Cross-tenant & lifecycle integration tests

**Description:** End-to-end tests: two businesses, upload/mark-ready/answer isolation; prompt-injection row in CSV (RAG-007) with stub LLM asserting outcome class; full HTTP flow.

**Acceptance criteria:**

- [ ] RAG-001, RAG-007 integration coverage
- [ ] One test documents E2E path from upload to answer

**Verification:**

- [ ] `uv run pytest` with `TEST_DATABASE_URL`

**Dependencies:** Tasks 8, 10, 14  
**Files likely touched:** `tests/test_rag_e2e.py`  
**Estimated scope:** Medium (3–5)

---

## Task 16: Fixture CSV, golden eval YAML, eval runner

**Description:** Add `whatsapp-ai-sales-agent/artifacts/fixtures/catalogue_sample.csv`; Ranganath-authored `artifacts/eval/rag_golden.yaml` (10–30 cases); `scripts/eval_rag.py` loading dataset against running API or in-process app (outcome class + keyword citations).

**Acceptance criteria:**

- [ ] RAG-009: script documented in plan/README; golden file versioned
- [ ] Eval runs against stub or local stack without secrets

**Verification:**

- [ ] `uv run python scripts/eval_rag.py --dataset whatsapp-ai-sales-agent/artifacts/eval/rag_golden.yaml`
- [ ] Manual: review golden file coverage

**Dependencies:** Task 14  
**Files likely touched:** `whatsapp-ai-sales-agent/artifacts/`**, `scripts/eval_rag.py`, README snippet  
**Estimated scope:** Medium (3–5)

---

## Task 17: E2E checkpoint & README touch-up

**Description:** Document happy path in `whatsapp-ai-sales-agent/README.md` or root README: compose up, migrate, upload CSV, mark-ready, curl answer. Confirm SPEC success criteria checklist.

**Acceptance criteria:**

- [ ] Reproducible steps for a new developer
- [ ] No secrets in docs

**Verification:**

- [ ] Manual dry-run following README
- [ ] `uv run pytest` green

**Dependencies:** Task 16  
**Files likely touched:** `whatsapp-ai-sales-agent/README.md`  
**Estimated scope:** Small (1)

---

## Checkpoint: RAG vertical complete (after Tasks 15–17)

- [ ] All RAG-001–RAG-012 mapped to tests or eval (budget handoff explicitly out of scope)
- [ ] `docker compose up --build` + full CSV → answer flow works
- [ ] Human sign-off before starting deferred modules (WhatsApp, conversation-ai, metering)
- [ ] Ready for incremental implementation (/implement per task)

---

## Implementation order summary

1 → 2 → 3 → **CP Foundation** → 4,5 (parallel ok) → 6 → 7 → 8 → **CP Ingest** → 9 → 10 → 11 → **CP Search** → 12 → 13 → 14 → 15 → 16 → 17 → **CP Complete**