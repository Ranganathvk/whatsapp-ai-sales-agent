# Capability Map: WhatsApp AI Sales Agent

**Status:** RAG-only near-term target **approved (2026-12-28 call, Ranganath)** — implement the RAG vertical end-to-end before any other product module.

**Sources:** [PRD](../docs/PRD.md) (product), [RAG_DESIGN](../docs/RAG_DESIGN.md) (RAG slice).

| Module id | Responsibility | Depends on |
|---|---|---|
| `workspace` | Businesses, memberships, roles, tenant isolation, business settings (`fallback_language`, hours later) | — |
| `knowledge-csv` | CSV upload, parse → `catalogue_item`, parse report, preview, mark-ready, withdraw, audit events | `workspace` |
| `retrieval` | Ready-only FTS (hybrid vectors later), `business_id` + language filters, metadata filters | `knowledge-csv` |
| `rag-answer` | Prompt assembly, OpenAI/Gemini JSON outcomes, citation validation, limit/handoff rules | `retrieval`, `workspace` (read-only flags) |
| `whatsapp-gateway` | Meta webhook verify/sign, normalize events, fast ack after durable accept | `workspace` |
| `conversation` | Conversation/message persistence, dedup, state (bot/human/pause), orchestration hooks | `workspace`, `whatsapp-gateway` |
| `conversation-ai` | Wire `rag-answer` into inbound flow, policy, context limits, outbound text | `conversation`, `rag-answer` |
| `leads-inbox` | Lead capture, shared inbox UI/API, assignment, takeover/resume | `conversation` |
| `metering-audit` | Usage events, quotas, audit log, operator visibility | `workspace`, `conversation` |

## Near-term build order (active — 2026-12-28)

**Goal:** Concretize and ship the **RAG vertical working end-to-end** (CSV ingest → mark-ready → FTS retrieval → `rag.answer` with citations / limit / RAG-006 handoff). No other product modules start until this exit is met ([SPEC-rag-v1.md](./SPEC-rag-v1.md) success criteria).

1. `workspace` — minimum membership / `business_id` tenant checks required by knowledge and retrieval (reuse or extend existing admin workspace domain; not a greenfield identity project).
2. `knowledge-csv` → `retrieval` → `rag-answer` — PRD M2 / RAG_DESIGN stage 1 (CSV only).

**Active spec:** [SPEC-rag-v1.md](./SPEC-rag-v1.md) (`knowledge-csv` + `retrieval` + `rag-answer`, with `workspace` prerequisites only).

## Deferred (after RAG is functional)

Do **not** start these until the RAG vertical above is demonstrably working end-to-end:

| Order (when resumed) | Module(s) | PRD alignment |
|---|---|---|
| 1 | `whatsapp-gateway` + `conversation` (minimal) | M1 vertical slice |
| 2 | `conversation-ai` | RAG on WhatsApp path; RAG_DESIGN R8 |
| 3 | `leads-inbox` | M3 |
| 4 | `metering-audit` | M4 (includes per–external-user daily token budget handoff) |

**Explicitly not in near-term RAG work:** WhatsApp, LangGraph/conversation holds, image/video ingest, embeddings hybrid, billing, dashboard beyond knowledge/RAG APIs, leads, and metering implementation (design notes in SPEC-rag-v1 may describe future handoff behavior without implementing it).