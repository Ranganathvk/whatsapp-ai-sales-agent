# AGENTS.md

Guidance for anyone, human or AI, changing this repository.

WhatsApp AI Sales Agent: a multi-tenant Python monorepo. It holds deployable services under `services/` and shared packages under `pkg/`, similar to `cmd/` and `pkg/` in Go.

## Repository structure

```text
services/                 deployable processes, one folder each
  migration/              one-shot database migration job
    main.py               entry point: upgrade, downgrade, current
    versions/             ordered migrations: 0001_workspace, 0002_knowledge
    env.py, alembic.ini   Alembic setup
    Dockerfile
  admin/                  admin API service (workspace & knowledge management)
    main.py               uvicorn entry point
    app.py                builds the FastAPI app
    deps.py               request session, actor id, services
    workspace/            businesses, members, roles, tenant isolation
    knowledge/            knowledge items: add, list, mark ready, withdraw

pkg/                      shared code used by more than one service or domain
  config/                 typed settings from environment variables
  db/                     Postgres engine, connection pool, sessions
  models/                 API request/response models and shared enums
  errors.py               shared error codes and AppError
  http.py                 request session, actor header, error handlers
  ids.py                  UUID parsing

tests/                    all tests
scripts/                  developer scripts
artifacts/                product spec, designs, contracts, backlog
AI_CONTEXT/               design and contract for each task
docs/                     PRD
docker-compose.yml        local Postgres (port 5433), migration, and admin
```

## Where code goes

| Adding | Put it in |
|---|---|
| A process that is deployed separately | `services/<name>/`, with its own entry point and `Dockerfile` |
| Admin API routes or business rules | `services/admin/<domain>/` |
| Code shared by more than one service or domain | `pkg/` |
| A table or column change | A new file in `services/migration/versions/` |

- Use `services/`, not `cmd/`: `cmd` is a Python standard library module.
- Imports go one way: `services/<name>` -> `pkg`. `pkg` never imports from `services`, and services never import each other.
- Create a folder only when a task needs it. No empty placeholders.
- Domain packages keep HTTP, business rules, and SQL in separate files: `http.py`, `service.py`, `repository.py`.

## Current state

- `services/admin` uses Postgres through `pkg/db`. It does not create tables. Run the migration job first.
- Schema lives only in `services/migration/versions/`.
- There is no retrieval, chunking, or RAG code. It was removed on purpose. Do not add it back until its backlog task starts.

## Rules

- **Scope:** work on one backlog task at a time and build only what it asks for. The order is in `artifacts/BACKLOG.md`. Ask before going beyond the task.
- **Design patterns:** Before writing code for a feature, read `docs/RAG_DESIGN.md` and implement the pattern it specifies for that feature—do not substitute another pattern; if the doc is silent on which pattern applies, ask the user instead of guessing.
- **Tenant isolation:** every business-scoped route checks membership first. A non-member gets the same 404 as for a business or item that does not exist.
- **Migrations:** never edit one that has been applied to a shared environment. Add a new one.
- **Secrets:** keep them in environment variables or `.env`, never in git.
- **Tests:** every behaviour change needs a test. Admin API tests need `TEST_DATABASE_URL`.
- **Acceptance criteria ↔ tests:** For the active task in `tasks/todo.md`, every acceptance criterion must map to at least one `test_*` whose name states that behavior in plain language (e.g. `test_non_member_upload_returns_404`). Vague names like `test_upload_works` do not satisfy a criterion. Before marking the task done or shipping, run `uv run python tasks/verify --task <n>` (or `./tasks/verify.sh --task <n>`) from the repo root; it runs four verification layers and exits non-zero if any fail. Layer 1 reads explicit criterion-to-test bindings from `tasks/verify-manifest.yaml` when present (fallback: keyword matcher on test names). If the script is missing, fall back to `uv run pytest --collect-only` and match names to criteria manually. Do not ship until verification passes.
- **Test file descriptions:** Start every test module with a one- or two-sentence module docstring in plain English that states what behaviors the file verifies, so a reader can understand purpose from the description alone without opening test bodies.
- **Ponytail:** On implementation and refactor work, follow the ponytail skill (`skills/ponytail/SKILL.md`, mirrored at `.agents/skills/ponytail/SKILL.md` for Cursor): smallest complete change, grep for existing helpers before duplicating behavior, finish callers and tests. Cursor loads `.cursor/rules/ponytail.mdc` (`alwaysApply: true`). User may say `stop ponytail` or `normal mode` to suspend for the session.

## Commands

```shell
uv sync --extra dev                        # install
uv run pytest                              # test; Postgres tests need TEST_DATABASE_URL
docker compose up --build                  # Postgres, migrate, then admin on port 8000
```

See the README for more on migrations.
