# Alembic revisions (run in order)

| Revision | File | Purpose |
|----------|------|---------|
| `0001` | `0001_workspace.py` | `business`, `membership`, hours, escalation |
| `0002` | `0002_knowledge.py` | `knowledge_item`, `knowledge_chunk` + FTS `search_vector` |
| `0003` | `0003_catalogue_rag.py` | `knowledge_source`, `catalogue_item`, `knowledge_event`; chunk catalogue metadata |

`0003` **must not** be added without `0001` and `0002` in the same repository: each `down_revision` points at the previous file.

On a greenfield `main` with no migrations committed yet, the first PR still ships **all three** files plus `services/migration/main.py`, `env.py`, and `alembic.ini`.