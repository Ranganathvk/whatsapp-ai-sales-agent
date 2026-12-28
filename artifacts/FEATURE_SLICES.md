# Feature slices (vertical plan)

> Sources: `artifacts/SPEC.md`, `artifacts/SYSTEM_HLD.contract.yaml`. No per-feature design.

## Document control

| Field | Value |
|-------|-------|
| SPEC / HLD reference | `artifacts/SPEC.md`; `artifacts/SYSTEM_HLD.contract.yaml` |
| Revision | initial |

## 1. Slicing principles

- One slice is one user-visible outcome, not a layer. Workspace, knowledge, and the customer thread stay apart. Database, API, and WhatsApp transport are not slices.
- A business must exist before anyone can mark information ready. Ready information must exist before the assistant may answer a real customer.
- Answering, holding, handoff, human reply, lead capture, and deleting that customer’s conversation and lead are one thread. Splitting them would leave handoff or deletion half-owned.
- Payment, order confirmation, negotiation, and industry workflows stay out. They are spec non-goals, not features.
- Technology and the WhatsApp connection method stay open. Slices name behavior, not a stack.

## 2. Feature catalog

| ID | Title | One-line outcome | Depends on |
|----|-------|------------------|------------|
| WORKSPACE | Business workspace | An owner has a business, members, hours, a monthly reply cap, pause and enable, a fallback language, and extra escalation rules, and one business cannot see another. | — |
| KNOWLEDGE | Ready knowledge | Any member can mark documents, catalogue entries, and policies ready or withdraw them, in the language of those facts. | WORKSPACE |
| CUSTOMER_THREAD | Customer thread | A WhatsApp customer is answered from ready knowledge, qualified, handed to a person, or held, and the owner can delete that conversation and its lead. | WORKSPACE, KNOWLEDGE |

## 3. Dependency view

```mermaid
flowchart LR
  WORKSPACE --> KNOWLEDGE
  WORKSPACE --> CUSTOMER_THREAD
  KNOWLEDGE --> CUSTOMER_THREAD
```

## 4. Traceability

| Feature ID | HLD / SPEC anchor |
|------------|-------------------|
| WORKSPACE | Containers `workspace`. REQ-FR-015 cap setting, REQ-FR-017 pause and resume-enable, REQ-FR-018 hours, REQ-NFR-001 isolation. Fallback language is stored here and applied in CUSTOMER_THREAD (REQ-FR-002). |
| KNOWLEDGE | Container `knowledge`. REQ-FR-002 sources, REQ-FR-012 withdraw or replace, REQ-FR-013 who may mark ready, REQ-FR-014 empty ready set as a fact this slice exposes. |
| CUSTOMER_THREAD | Containers `conversation`, `leads`. REQ-FR-001 through REQ-FR-011 behavior on a message, REQ-FR-014 hold when nothing is ready, REQ-FR-015 cap enforcement, REQ-FR-016 delete, REQ-NFR-002 support read and resume. |

## 5. Suggested implementation sequence

1. **WORKSPACE** — Later slices need a business, roles, and the settings they enforce.
2. **KNOWLEDGE** — The assistant may not answer a real customer until something is ready.
3. **CUSTOMER_THREAD** — Uses the business settings and the ready set for test, enable, answer, hold, handoff, lead, and delete.

## 6. Open questions

- Narrower customer segment is still chosen before a pilot. It does not add a slice.
- Pilot country, retention, and market-specific privacy are unnamed. No retention slice.
- Who may add or remove extra escalation rules is unnamed. WORKSPACE stores them; CUSTOMER_THREAD applies the floor that cannot be removed.
- How a business connects WhatsApp is unnamed. CUSTOMER_THREAD owns send and receive once a channel exists, not the connection product.
- Technology for all four containers is unnamed. `/design` chooses it per slice.
- CUSTOMER_THREAD is the large slice on purpose so the customer outcome stays one vertical. Split it only if `/design CUSTOMER_THREAD` cannot stay one feature.
