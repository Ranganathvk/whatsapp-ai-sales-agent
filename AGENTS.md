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
  ingest/                 catalogue CSV parse job (cron or on-demand)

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
- **Tenant isolation:** every business-scoped route checks membership first. A non-member gets the same 404 as for a business or item that does not exist.
- **Migrations:** never edit one that has been applied to a shared environment. Add a new one.
- **Secrets:** keep them in environment variables or `.env`, never in git.
- **Tests:** every behaviour change needs a test. Admin API tests need `TEST_DATABASE_URL`.

## Commands

```shell
uv sync --extra dev                        # install
uv run pytest                              # test; Postgres tests need TEST_DATABASE_URL
docker compose up --build                  # Postgres, migrate, then admin on port 8000
```

See the README for more on migrations.
