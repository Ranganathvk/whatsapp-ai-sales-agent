# System high-level design

> Sources: `artifacts/SPEC.md`. `docs/PRD.md` is the interview source named in the spec. Unconfirmed PRD architecture is not part of this design.

## Document control

| Field | Value |
|-------|-------|
| SPEC reference | `artifacts/SPEC.md` (product intent through REQ-FR-018 and REQ-NFR-002) |
| Revision | initial |

## 1. Problem & outcomes

A small or medium business receives pre-sales questions on WhatsApp. v1 answers from that business’s approved information, records a lead when the customer shows buying intent, and routes the conversation to a person. It does not take payment, confirm an order, or negotiate.

v1 is working for one business when the owner can enable only after a private test that shows the reply and its ready source; a real customer gets an answer, a stated limit, or a handoff notice; buying intent creates a lead; a person at the business can reply after a handoff; and the owner can see a pause caused by no ready information or the monthly reply cap.

## 2. Scope & non-goals

**In scope:** One business’s pre-sales WhatsApp conversation. Products, services, or both, as that business’s own information. Answer, qualify, and hand off.

**Out of scope for v1:** Industry workflows (salon, clinic, restaurant operations, and similar). Payment collection, order confirmation, and negotiation of price, discount, or terms. A narrower vertical is not part of v1 behavior.

## 3. Stakeholders & actors

| Actor | What they do |
|-------|----------------|
| Customer | Writes on WhatsApp. Receives an answer, a stated limit, a handoff notice, or silence while a message is held. |
| Owner | Enables and pauses the assistant, runs the private test, sets hours, the monthly reply cap, and the fallback language, and deletes a conversation and its lead. |
| Sales staff | Sees conversations and leads, replies as themselves, resumes the assistant. Cannot delete, set hours, or run the enable test. |
| Member | May mark information ready or withdraw it, including a member who cannot send or resume. That member can view a conversation and cannot send. |
| Support | May read one paused conversation and resume its assistant. Both actions are recorded. Cannot change leads, knowledge, or settings, and cannot send or delete. |

## 4. System context

The product is one system used by many businesses. A member sees only their own business. WhatsApp is the only customer channel named in the spec.

```mermaid
flowchart LR
  customer[Customer]
  owner[Owner]
  sales[Sales staff]
  member[Member]
  support[Support]
  whatsapp[WhatsApp]

  subgraph product [WhatsApp AI Sales Agent]
    workspace[Workspace]
    knowledge[Knowledge]
    conversation[Conversation]
    leads[Leads]
  end

  customer <--> whatsapp
  whatsapp <--> conversation
  owner --> workspace
  owner --> knowledge
  owner --> conversation
  sales --> conversation
  sales --> leads
  member --> knowledge
  support --> conversation
  workspace --> conversation
  knowledge --> conversation
  conversation --> leads
```

## 5. Logical structure (modules / containers)

Technology is not named in the spec. Each container is a responsibility boundary, not a deployment choice.

| Id | Name | Responsibility | Technology |
|----|------|----------------|------------|
| workspace | Workspace | Business boundary, members, stated hours, monthly reply cap, pause and enable, fallback language, extra escalation rules | TBD |
| knowledge | Knowledge | Documents, catalogue entries, and policies; ready or withdrawn; language of each ready fact | TBD |
| conversation | Conversation | Customer messages, private owner test, assistant replies, stated limits, handoff silence, human replies, held messages | TBD |
| leads | Leads | Buying intent, short summary, volunteered contact, status, follow-up owner | TBD |

## 6. Key workflows

- **Enable.** At least one ready source exists. The owner runs a private test that shows the reply and the ready source, or that no source supported a stated limit. The test is not sent to a customer, creates no lead, and does not count toward the cap. The owner then enables the assistant.
- **Hold.** Before enable, while paused by the owner, while nothing is ready, and while the monthly assistant-reply cap is reached, the assistant sends nothing and creates no lead. Owner and sales staff can see the message and reply. Cap pause ends on its own when usage is back under the cap. An empty ready set needs a new source, a new test, and a new enable. An owner pause turns back on without a new test if something ready remains.
- **Answer.** An enabled assistant uses only ready information, in a language that fact was marked ready. It prefers the customer’s language when a ready source exists in it; otherwise the owner’s fallback ready language. It does not translate, guess, or use the public web or general knowledge. A missing fact is a stated limit. A conflict on price, stock, discount, or policy hands off on that turn.
- **Handoff.** Also when the customer asks for a person, the question is still unresolved after the stated limit, or the topic is a threat of harm, a request for legal action, or a danger to health or physical safety. The business cannot turn that floor off. The notice says a person will take over, including outside stated hours, and does not say the person is available now. The assistant then stays silent until the owner or sales staff resumes it. A human reply does not resume it.
- **Lead.** Created only for buying intent: price, availability, a quote, a next step, or how to buy. Owner or sales staff set status and follow-up owner. No industry script.
- **Hours.** The owner sets stated hours. They do not turn the assistant off.
- **Delete.** Only the owner deletes a conversation and its lead. Later answers do not use that conversation. Ready information stays.
- **Knowledge change.** Any member may mark ready or withdraw. A new answer uses only what is still ready. An answer already sent stays as it was.

## 7. Interfaces & integrations

| Id | Consumer | Provider | Protocol | Auth | Notes |
|----|----------|----------|----------|------|-------|
| whatsapp | Conversation | WhatsApp | TBD | TBD | The only customer channel in the spec. How a business connects an account is not specified. |
| member_access | Owner, sales staff, member | Workspace, Knowledge, Conversation, Leads | TBD | TBD | Scoped to that member’s business. |
| support_access | Support | Conversation | TBD | TBD | Read of one paused conversation and resume, both recorded. |

## 8. Cross-cutting concerns

- **Approved facts.** Conversation may state a sales fact only from Knowledge that is still ready, in an approved language. Conflicts hand off. Limits stay limits.
- **Business isolation.** Every read and change of conversations, leads, knowledge, and settings is inside one business. Support is the only outside path, and it is narrow and recorded.
- **Human control.** Handoff silences the assistant. Owner controls enable, pause, hours, cap, fallback language, and deletion. Sales staff can reply and resume. Knowledge readiness is not limited to those roles.
- **Held messages.** Four stops share one customer-visible behavior: not enabled, owner pause, nothing ready, monthly cap. The owner can tell a cap pause from an empty ready set. The spec also requires the owner to see those two; it does not say the owner-pause reason must be labeled the same way.
- **Usage.** The cap counts assistant replies per calendar month in the business’s time zone. Person replies and the private test do not count.

## 9. Risks, assumptions, open questions

**Risks**

- Buying intent has no industry script, so a price question and a general question must be separated without a vertical template.
- A stated limit can still be filled by a confident guess. The answer path has to refuse that.
- Any member can withdraw the last ready source and stop the assistant.

**Assumptions**

- One product holds many businesses and enforces the boundary inside that product. The spec requires isolation; it does not require a separate install per business.

**Open questions**

- Narrower customer segment: chosen after interviews, before a pilot. Not part of v1 behavior.
- Pilot country is unnamed. Retention and market-specific privacy duties stay open until then.
- Who may add or remove extra escalation rules. The spec says the business may add them and cannot remove the floor. It does not name the role.
- Technology for every container, and the WhatsApp connection and message path.

## 10. Traceability (lightweight)

SPEC already uses stable IDs. Those IDs are reused here. No `SYS-REQ-*` ids were added.

| ID | SPEC anchor | HLD § |
|----|-------------|-------|
| REQ-FR-001 | Answer, lead, hand off | §§1, 6 |
| REQ-FR-002 | Ready facts and language | §§6, 8 |
| REQ-FR-003 | Missing fact versus conflict | §6 |
| REQ-FR-004 | Handoff floor | §6 |
| REQ-FR-005 | Notice, then silence until resume | §6 |
| REQ-FR-006 | Human reply while silent | §§3, 6 |
| REQ-FR-007 | When a lead is created | §6 |
| REQ-FR-008 | Lead contents and follow-up | §§5, 6 |
| REQ-FR-009 | Test, then owner enable | §6 |
| REQ-FR-010 | Hold before enable | §6 |
| REQ-FR-011 | Hours do not stop answers | §6 |
| REQ-FR-012 | Withdrawn information | §6 |
| REQ-FR-013 | Who may mark ready | §§3, 6 |
| REQ-FR-014 | Nothing ready stops answers | §6 |
| REQ-FR-015 | Monthly assistant-reply cap | §§6, 8 |
| REQ-FR-016 | Owner deletes conversation and lead | §6 |
| REQ-FR-017 | Owner pause | §6 |
| REQ-FR-018 | Owner sets hours | §6 |
| REQ-NFR-001 | One business cannot see another | §§4, 8 |
| REQ-NFR-002 | Recorded support read and resume | §§3, 7 |
