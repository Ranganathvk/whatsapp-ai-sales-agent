# Product specification — WhatsApp AI Sales Agent

> **This is the canonical product specification for this repo.** High-level product intent only. Interview source: `docs/PRD.md`. Unconfirmed PRD material is not copied here.

## Abstraction level (mandatory)

**SPEC = high-level product intent only** — what and why, not how to build it.

| Belongs in SPEC | Defer elsewhere |
|-----------------|-----------------|
| Goals, users, product boundary, in/out of scope | System structure, major components → **`SYSTEM_HLD`** (`/grillme hld`, `/system-hld`) |
| Functional & non-functional requirements (testable, technology-agnostic) | APIs, events, schemas, data models → **`<FEATURE>_DESIGN`** (`/grillme lld`, `/design`) |
| Locked design principles & success criteria (measurable at product level) | Frameworks, languages, libraries, file layout, deployment topology |
| Risks & open items at **intent** level | Implementation detail |

## Summary

WhatsApp AI Sales Agent helps a small or medium business answer pre-sales questions on WhatsApp, record a lead when a customer shows intent, and route the conversation to a person. v1 is horizontal: it does not assume one industry. The assistant does not take payment, confirm an order, or negotiate terms.

## Product boundary

- **In scope:** Small and medium businesses that handle pre-sales conversations on WhatsApp. A business may describe products, services, or both. A customer conversation may be answered, qualified, and handed to a person.
- **Out of scope (v1):** Industry-specific workflows (for example salon, clinic, or restaurant operations). Payment collection, order confirmation, and negotiation of price, discount, or terms.

## Core goal

- Answer a customer only from information that business has approved and marked ready.
- Record a lead when the customer shows buying intent: a price, availability, quote, next step, or how to buy. A general question does not create a lead.
- Route the conversation to a person when a human should take over. After that notice, the assistant stays silent until an owner or sales staff member of that business resumes it.
- Leave payment, order confirmation, and negotiation with a person.

## Design principles (locked)

1. **Approved facts only** — A price, stock level, discount, policy, or other sales claim is stated only when it comes from information the business added and marked ready, and only in a language in which that fact was marked ready. The assistant does not guess, does not translate that fact into another language, and does not treat the public web or general knowledge as fact. A stated limit and a handoff notice use that same language and are not translated. When ready information exists in the customer’s language, the assistant uses that language. If it does not, and more than one ready language exists, the assistant uses the fallback ready language the owner chose.
2. **Gaps and conflicts are different** — A missing fact is stated as a limit. A conflict on price, stock, discount, or policy is handed to a person on that turn. The assistant does not choose between conflicting sales facts.
3. **A handoff floor** — The assistant hands off when the customer asks for a person, when the question is still unresolved after the stated limit, or when the topic is a threat of harm to a person, a request for legal action, or a danger to health or physical safety. The business cannot turn these off. The business may add further escalation rules.
4. **Handoff silences the assistant** — On handoff, the assistant tells the customer a person will take over, then sends nothing further until an owner or sales staff member of that business resumes it. A read-only member cannot resume it. Someone outside the business cannot resume it except as a recorded, exceptional support action. While the assistant is silent, an owner or sales staff member may reply to the customer as themselves. A read-only member can view the conversation and cannot send. Resuming the assistant is a separate action.
5. **A lead is generic** — A lead records buying intent, a short summary, and contact details only when the customer volunteered them. The WhatsApp conversation identifies the customer. Owner or sales staff set status and who should follow up. v1 has no industry-specific qualification script.
6. **Enabled only after a test** — The assistant answers real customers only after at least one document, catalogue entry, or policy is marked ready, the owner has run a test conversation, and the owner has enabled the assistant. The test is shown only to the owner. It shows the reply and the ready source it used. If the reply stated a limit, the test shows that no ready source supported the missing fact. The test is not sent to a real customer, does not create a lead, and does not count toward the monthly reply cap. Before enable, a real customer message is held: the assistant sends nothing and does not create a lead. Owner and sales staff can see it and reply as themselves.
7. **Hours do not turn the assistant off** — Outside the business’s stated hours, an enabled assistant still answers and creates leads under the same rules. If a handoff fires, the customer hears the same notice: a person will take over. That notice does not say the person is available now. The assistant then stays silent. It does not promise an immediate human reply.
8. **One business cannot see another** — A member sees conversations, leads, approved information, and settings only for their own business. The only outside access in v1 is a recorded support action: support may read the paused conversation and resume the assistant. Support cannot change leads, approved information, or settings, and cannot send a customer reply.
9. **New answers follow the current ready set** — After information is withdrawn or replaced, a new answer uses only what is still ready. An answer already sent stays as it was. If nothing ready remains, the assistant stops answering real customers. Messages are held as they are before enable. The owner enables it again only after a new ready source and a new test.
10. **Conversation limits are not knowledge limits** — Every member of the business may mark information ready or withdraw it, including a member who cannot send a customer reply or resume the assistant.
11. **The owner caps usage** — The owner sets a monthly cap on assistant replies for that business, in the business’s time zone. Replies sent by a person do not count. At the cap, real customer messages are held: the assistant sends nothing and does not create a lead. Owner and sales staff can see them and reply. The assistant answers again on its own once usage is under the cap, including when the month resets. No new test is required. The owner can see that the pause is the cap.
12. **The owner deletes a customer record** — Only the owner may delete a customer’s conversation and its lead. Later answers do not use that conversation. Approved documents, catalogue entries, and policies stay. Sales staff, a member who cannot send, and support cannot delete them.
13. **The owner can pause** — The owner may pause an enabled assistant without withdrawing ready information. Real customer messages are then held, as they are before enable. Sales staff can see them and reply. The owner turns it back on without a new test, as long as something ready remains.
14. **The owner sets hours** — The owner sets the business’s stated hours. Sales staff and other members can see those hours and cannot change them.

## Functional requirements

| ID | Requirement | Notes |
|----|-------------|-------|
| REQ-FR-001 | In a customer conversation, the assistant answers from the business’s approved information, records a lead when the customer shows intent, and can route the conversation to a person. | Payment, order confirmation, and negotiation are out of scope. |
| REQ-FR-002 | The assistant states a sales fact only when that fact is in information the business added and marked ready (documents, catalogue entries, or policies), and only in a language in which that fact was marked ready. A stated limit and a handoff notice use that same language. When ready information exists in the customer’s language, the assistant uses that language. If it does not, and more than one ready language exists, the assistant uses the fallback ready language the owner chose. | The assistant does not translate. Public web pages and general knowledge are not sources of fact. |
| REQ-FR-003 | When a requested sales fact is missing, the assistant states that limit and does not invent the fact. When approved information conflicts on price, stock, discount, or policy, the assistant hands the conversation to a person on that turn. | The assistant does not pick a side in a conflict. |
| REQ-FR-004 | The assistant also hands the conversation to a person when the customer asks for a person, when the question is still unresolved after the stated limit, or when the topic is a threat of harm to a person, a request for legal action, or a danger to health or physical safety. | The business cannot turn these topics off. The business may add further escalation rules. Those rules do not remove this floor. |
| REQ-FR-005 | On handoff, the assistant tells the customer that a person will take over, then sends no further messages in that conversation until an owner or sales staff member of that business resumes the assistant. | A read-only member cannot resume it. Someone outside the business cannot resume it except as a recorded, exceptional support action. |
| REQ-FR-006 | While the assistant is silent after a handoff, an owner or sales staff member of that business may send a reply to the customer as themselves. | A read-only member can view the conversation and cannot send. Sending a reply does not resume the assistant. |
| REQ-FR-007 | The assistant creates a lead when the customer shows buying intent: asking about price, availability, a quote, a next step, or how to buy. | A general question does not create a lead. |
| REQ-FR-008 | A lead contains the buying intent, a short summary, and any contact detail the customer volunteered. An owner or sales staff member can set its status and who should follow up. | The WhatsApp conversation identifies the customer. v1 has no industry-specific qualification script. |
| REQ-FR-009 | The assistant answers real customers only after all of the following are true: at least one document, catalogue entry, or policy is marked ready; the owner has run a test conversation; the owner has enabled the assistant. | The test is shown only to the owner. It shows the reply and the ready source it used. If the reply stated a limit, the test shows that no ready source supported the missing fact. The test is not sent to a real customer, does not create a lead, and does not count toward the monthly reply cap. |
| REQ-FR-010 | Before the assistant is enabled, a real customer message is held. The assistant sends nothing and does not create a lead. An owner or sales staff member can see the message and reply as themselves. | |
| REQ-FR-011 | Outside the business’s stated hours, an enabled assistant still answers and creates leads under the same rules. A handoff uses the same notice as at any other time: a person will take over. The notice does not say the person is available now. The assistant then stays silent. | This does not promise an immediate human reply. |
| REQ-FR-012 | After a document, catalogue entry, or policy is withdrawn or replaced, a new answer does not use the withdrawn version. | An answer already sent stays as it was. |
| REQ-FR-013 | Any member of the business may mark a document, catalogue entry, or policy ready, or withdraw it. | A member who cannot send a customer reply or resume the assistant still has this authority. |
| REQ-FR-014 | If no ready information remains, the assistant stops answering real customers. Messages are held as they are before enable: the assistant sends nothing and does not create a lead. | The owner enables it again only after a new ready source and a new test. Owner and sales staff can see held messages and reply as themselves. |
| REQ-FR-015 | The owner sets a cap on assistant replies per calendar month for that business, using the business’s time zone. Replies sent by a person do not count. At the cap, real customer messages are held: the assistant sends nothing and does not create a lead. It answers again on its own once usage is under the cap, including when the month resets. | Owner and sales staff can see held messages and reply. No new test is required. The owner can see that the pause is the cap. |
| REQ-FR-016 | Only the owner may delete a customer’s conversation and its lead. Later answers do not use that conversation. | Approved documents, catalogue entries, and policies stay. Sales staff, a member who cannot send, and support cannot delete them. |
| REQ-FR-017 | The owner may pause an enabled assistant without withdrawing ready information. Real customer messages are held: the assistant sends nothing and does not create a lead. | Sales staff can see held messages and reply. The owner turns the assistant back on without a new test, as long as something ready remains. |
| REQ-FR-018 | The owner sets the business’s stated hours. Sales staff and other members can see those hours and cannot change them. | Outside those hours, an enabled assistant still answers, as in REQ-FR-011. |

## Non-functional requirements / constraints

| ID | Requirement | Notes |
|----|-------------|-------|
| REQ-NFR-001 | A member of a business can see that business’s conversations, leads, approved information, and settings, and cannot see another business’s. | |
| REQ-NFR-002 | A recorded support action may read the paused conversation of another business and resume its assistant. The read and the resume are both recorded. | Support cannot change leads, approved information, or settings, and cannot send a customer reply. |

## Success criteria (v1)

For one business, v1 is working when all of the following are true:

- The owner can enable the assistant only after a private test that shows the reply and the ready source it used.
- A real customer receives an answer from ready information, a stated limit, or a handoff notice.
- A buying-intent message creates a lead.
- After a handoff, a person at that business can reply.
- The owner can see when the assistant is paused because nothing is ready or the monthly reply cap was reached.

## Known tricky parts

- A horizontal customer set means “buying intent” has to be recognized without an industry script. A price question and a how-to-buy question should create a lead; a general question should not.
- A stated limit has to stay a limit. The assistant can still sound confident while filling the gap with a guess.

## Open items (TBD in implementation)

- **Narrower customer segment:** v1 stays horizontal. A narrower vertical must be chosen after customer interviews and before a pilot.
- **Pilot country:** not chosen. Retention and market-specific privacy duties stay open until that country is named, before a pilot.

## Decision log

| Date | Decision |
|------|----------|
| 2026-10-12 | v1 customer is any small or medium business handling pre-sales on WhatsApp. Products and services are both allowed as that business’s own information. No industry workflow ships in v1. Narrow the segment before a pilot. |
| 2026-10-12 | A v1 customer conversation answers, qualifies, and hands off. The assistant does not take payment, confirm an order, or negotiate terms. |
| 2026-10-12 | Sales facts come only from documents, catalogue entries, and policies the business added and marked ready. The assistant does not guess, and does not use the public web or general knowledge as fact. |
| 2026-10-12 | A missing sales fact is stated as a limit. A conflict on price, stock, discount, or policy is handed to a person on that turn. |
| 2026-10-12 | The assistant also hands off when the customer asks for a person, when the question is still unresolved after the stated limit, or when the topic is a complaint about harm, a legal demand, or a safety issue. The business may add further escalation rules. |
| 2026-10-12 | On handoff, the assistant tells the customer a person will take over, then stays silent until an authorized person resumes it. |
| 2026-10-12 | An owner or sales staff member of that business may resume the assistant. A read-only member cannot. Someone outside the business cannot, except as a recorded, exceptional support action. |
| 2026-10-12 | While the assistant is silent, an owner or sales staff member may reply to the customer as themselves. A read-only member can view and cannot send. Resuming the assistant is a separate action. |
| 2026-10-12 | A lead is created when the customer shows buying intent: price, availability, a quote, a next step, or how to buy. A general question does not create a lead. |
| 2026-10-12 | A lead contains the buying intent, a short summary, and contact details only if the customer volunteered them. Owner or sales staff set status and follow-up owner. No industry-specific script. |
| 2026-10-12 | The assistant answers real customers only after one ready source, an owner’s test conversation, and the owner enabling it. |
| 2026-10-12 | Before enable, a real customer message is held. The assistant sends nothing and does not create a lead. Owner and sales staff can see it and reply as themselves. |
| 2026-10-12 | Outside stated hours, an enabled assistant still answers and creates leads under the same rules. It does not promise an immediate human reply. |
| 2026-10-12 | Outside stated hours, a handoff uses the same notice: a person will take over. The notice does not say the person is available now. The assistant then stays silent. |
| 2026-10-12 | A member sees only their own business’s conversations, leads, approved information, and settings. |
| 2026-10-12 | Recorded support may read the paused conversation and resume the assistant. Support cannot change leads, approved information, or settings, and cannot send a customer reply. |
| 2026-10-12 | After approved information is withdrawn or replaced, a new answer uses only what is still ready. An answer already sent stays as it was. |
| 2026-10-12 | Any member of the business may mark information ready or withdraw it, including a member who cannot send a customer reply or resume the assistant. Those send and resume limits stay. |
| 2026-10-12 | The owner’s test shows the reply and the ready source it used. A stated limit shows that no ready source supported the missing fact. |
| 2026-10-12 | If nothing ready remains, the assistant stops. Messages are held until the owner enables it again after a new ready source and a new test. |
| 2026-10-12 | The owner sets a usage cap for that business. |
| 2026-10-12 | At the cap, messages are held and no lead is created. The assistant answers again on its own once usage is under the cap. No new test is required. The owner can see that the pause is the cap. |
| 2026-10-12 | The cap counts assistant replies per calendar month in the business’s time zone. Replies sent by a person do not count. |
| 2026-10-12 | The owner’s test is shown only to the owner. It is not sent to a real customer, does not create a lead, and does not count toward the monthly reply cap. |
| 2026-10-12 | v1 is working for one business when the owner can enable only after a private test that shows the reply and its source; a real customer gets an answer, a stated limit, or a handoff notice; buying intent creates a lead; a person at the business can reply after a handoff; and the owner can see a pause caused by no ready information or the monthly cap. |
| 2026-10-12 | A sales fact is stated only in a language in which that fact was marked ready. The assistant does not translate it. |
| 2026-10-12 | A stated limit and a handoff notice use the language of the ready information. They are not translated. |
| 2026-10-12 | When ready information exists in the customer’s language, the assistant uses that language. It does not translate. |
| 2026-10-12 | If the customer’s language is not ready and more than one ready language exists, the assistant uses the fallback ready language the owner chose. It does not translate. |
| 2026-10-15 | Only the owner may delete a customer’s conversation and its lead. Later answers do not use that conversation. Approved information stays. Sales staff, a member who cannot send, and support cannot delete them. |
| 2026-10-15 | The owner may pause an enabled assistant without withdrawing ready information. Messages are held. The owner turns it back on without a new test, as long as something ready remains. Sales staff can see held messages and reply. |
| 2026-10-15 | The handoff floor includes a threat of harm to a person, a request for legal action, or a danger to health or physical safety. The business cannot turn these off. Other topics are extra rules the business adds. |
| 2026-10-15 | The owner sets the business’s stated hours. Sales staff and other members can see those hours and cannot change them. |
