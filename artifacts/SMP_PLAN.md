# SMP plan — Strong minimum product

> Track in Notion: [SMP plan — Strong minimum product](https://app.notion.com/p/43aab87c832f8154b74bda569333c465) (child of Whatsapp sales agent).  
> Source of truth for incremental build; aligns with `artifacts/SPEC.md` and S1–S7 sprints.

## Summary

**Strong minimum product (SMP):** For **one business**, an owner uploads approved facts, runs a **private test**, **enables** the assistant, and a customer gets **grounded answers**, **holds**, **handoff**, and **leads** on buying intent—with full **owner control** (pause, cap, delete).

## SMP in one sentence

WhatsApp-ready AI pre-sales for SMBs: answers only from **your** approved documents; stops and hands off when it should; captures leads on intent; you stay in control. **First ship:** full behavior on **API** (demo); **WhatsApp** is transport in **S7**.

## What SMP is not

- Payments, orders, negotiation, industry workflows
- Public-web or general-knowledge answers; translation of ready facts
- Billing, full analytics, production-scale Meta onboarding
- Retention/legal pack until pilot country is chosen

## Three verticals

| Vertical | Sprints | SMP must prove |
|----------|---------|----------------|
| WORKSPACE | S1, S2 | Isolation; hours, cap, pause/enable gates, fallback language, escalation topics |
| KNOWLEDGE | S3, S4 | Upload → extract → ready/withdraw; ready set drives answers; empty ready resets enable |
| CUSTOMER_THREAD | S5, S6 | Test, enable, answer/limit/handoff, holds, human reply, resume, lead, owner delete, support exception |
| WhatsApp | S7 | Adapter only — same thread engine |

**Channel:** S5–S6 = application **API** (simulator / thin UI). S7 = WhatsApp webhook + outbound.

## Delivery phases (build incrementally)

| Phase | Sprints | Shareable outcome |
|-------|---------|-------------------|
| P0 Tenant core | S1–S2 | Multi-tenant business + policy knobs |
| P1 Truth layer | S3–S4 | Answers only from marked-ready content |
| P2 Assistant core | S5–S6 | **SMP demo** end-to-end on API |
| P3 WhatsApp | S7 | Same SMP on WhatsApp for one pilot |

## SMP capabilities checklist

### A. WORKSPACE (S1 + S2)

- [ ] Create business; owner; sales; read-only member
- [ ] Cross-business isolation on reads
- [ ] Hours, monthly cap (business TZ), fallback language
- [ ] Pause / unpause; enable only if ready + owner test passed
- [ ] Extra escalation topics (owner write; handoff floor fixed)

**Implementation note:** S1 workspace core exists on branch `cursor/workspace-s1-core-engine` (partial).

### B. KNOWLEDGE (S3 + S4)

- [ ] Upload PDF/TXT/MD/CSV; language tag; draft
- [ ] Extract text; failures visible to members
- [ ] Mark ready / withdraw / replace lineage
- [ ] Empty ready set → assistant off + re-test to enable

**Gate:** Approve `KNOWLEDGE` DB/API contracts in repo.

### C. CUSTOMER_THREAD — core engine (S5 + S6)

Single engine: message in → policy + retrieval → message out.

- [ ] Threads + messages (customer / assistant / human)
- [ ] Holds: pre-enable, pause, no ready, at cap — no lead
- [ ] Owner test: reply + source; no lead; no cap count
- [ ] Answer from ready only; missing → limit; conflict → handoff
- [ ] Handoff notice → silence; human reply; resume assistant
- [ ] Lead on buying intent; status / follow-up owner
- [ ] Owner deletes conversation + lead
- [ ] Support: read one paused thread + resume (audited)

**Gate:** `/design CUSTOMER_THREAD` before implementation.

### D. WhatsApp (S7)

- [ ] Inbound webhook → threads
- [ ] Outbound send; customer identity mapping
- [ ] Do not reimplement holds, RAG, handoff, or leads

## SMP success scorecard (from SPEC)

For one pilot business, SMP is done when:

1. Enable only after private test showing reply + source (or visible limit).
2. Customer gets answer, stated limit, or handoff notice.
3. Buying intent creates a lead.
4. After handoff, a person at the business can reply.
5. Owner sees pause reason: nothing ready or monthly cap.

Plus: automated acceptance per slice; recorded API demo script.

## Logical architecture

| Container | Role |
|-----------|------|
| workspace | Settings, membership, assistant state, cap, enable preconditions |
| knowledge | Items, extraction, ready set, workspace signals |
| conversation | Threads, messages, holds, handoff, test vs prod, cap count |
| leads | Generic leads linked to thread |
| answer orchestrator | Retrieve ready set → limit / handoff / answer (CUSTOMER_THREAD design) |
| channel adapter | API (S5–S6); WhatsApp (S7) |

## Planning sequence (before more code)

1. Freeze SMP = P2 API demo; S7 = P3.
2. `/design CUSTOMER_THREAD`
3. Approve KNOWLEDGE contracts
4. `/tasksplit` per slice → Notion Project tasks
5. 10-step demo script (upload → test → enable → chat → handoff → lead)
6. One ADR: stack (DB, LLM boundary, optional queue)

## Notion tracking

- **Project:** Whatsapp sales agent
- **Sprints:** S1–S7 subpages
- **Tasks:** Project tasks database (Sprint + Epic properties)
- **Epics:** WORKSPACE / KNOWLEDGE / CUSTOMER_THREAD rollups + E1.1–E7.1