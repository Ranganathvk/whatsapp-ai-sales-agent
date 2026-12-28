# Feature design — KNOWLEDGE (Ready knowledge)

> Sources: `artifacts/SPEC.md`, `artifacts/FEATURE_SLICES.contract.yaml`, `artifacts/WORKSPACE.contract.yaml` (approved).
> Contract: `artifacts/KNOWLEDGE.contract.yaml`.

## 1. Intent & questions (`clarify`) — approved

**Outcome.** Any member of a business can upload documents, catalogue entries, and policies as files, tag each item with the language its facts were approved in, and mark it ready or withdraw it. New answers read only what is ready. Withdrawing the last ready item stops the assistant until the owner re-tests and re-enables it.

**Decided at clarify**

- Input form: **file upload only** (PDF, TXT, MD, CSV). No inline text or catalogue authoring. A CSV file is one item whose rows are its catalogue facts.
- Lifecycle: new items and replacements start as `draft`. Only an explicit "mark ready" makes an item usable.
- Replacement is safe: a replacement stays `draft` while the prior `ready` version keeps serving answers. Marking the replacement ready retires the prior version in the same change.
- Withdrawing or retiring an item removes it from new answers at once. Sent answers stay as sent (REQ-FR-012).

## 2. Impact (`impact`) — skipped

No consumer repo code exists in this workspace. Design is spec-driven.

## 3. Research (`research`) — skipped

Source rules are already locked in SPEC (REQ-FR-002, REQ-FR-012, REQ-FR-013, REQ-FR-014).

## 4. Design (`design`) — approved

**Decision A approved (2026-12-10): any business member may upload a file and create a draft.**

### 4.1 Behaviour

- **Upload.** A member uploads one file, names its kind (document, catalogue, or policy), and sets its language tag. Upload creates a `draft` item. Unsupported types and oversize files are refused.
- **Extraction preview.** The file is converted to text. A member reviews that text before marking it ready. An extraction failure leaves the item `draft` with a stated reason.
- **Mark ready.** Requires a non-empty extracted text and a language tag. Any member may do it (REQ-FR-013). If a replacement is being marked ready, the prior ready version is retired in the same change.
- **Withdraw.** Any member may withdraw a ready item. The item stops serving new answers at once.
- **Ready set.** A derived view per business: ready items and their language tags. Two signals go to WORKSPACE:
  - `has_ready_knowledge` is true when at least one item is ready.
  - `ready_languages` lists each ready language tag, for the fallback rule.
- **Empty ready set.** When the last ready item is withdrawn, KNOWLEDGE clears `has_ready_knowledge` and `owner_test_passed` in WORKSPACE, and WORKSPACE sets `assistant_state` to `off` (REQ-FR-014). Enable again then needs a new ready item and a new owner test.
- **Retrieval for answers.** CUSTOMER_THREAD asks for ready items of one business, filtered by language. It receives only ready items of that business.

### 4.2 Acceptance criteria

- **AC-001** Given a member, when they upload a PDF, TXT, MD, or CSV file with a kind and language tag, then an item is created as `draft` and is not used in any answer.
- **AC-002** Given an upload of any other file type or a file over the size limit, then the upload is refused and nothing is stored.
- **AC-003** Given an item whose extraction fails, then it stays `draft` and the stated reason is visible to members.
- **AC-004** Given a draft item with extracted text and a language tag, when any member marks it ready, then it is ready and included in the ready set.
- **AC-005** Given a draft item with no language tag, when a member tries to mark it ready, then it is refused.
- **AC-006** Given a ready item that is replaced, when the replacement is marked ready, then the prior version is retired in the same change and no ready set shows both.
- **AC-007** Given a replacement still in draft, then answers keep using the prior ready version.
- **AC-008** Given a ready item, when any member withdraws it, then it is absent from later answer retrieval and sent answers are unchanged.
- **AC-009** Given the last ready item is withdrawn, then WORKSPACE `has_ready_knowledge` becomes false, `owner_test_passed` becomes false, and `assistant_state` becomes `off`.
- **AC-010** Given a business, when another business's member or support requests its items, then the request is refused.

### 4.3 Operations (to be refined at `api`)

| Operation | Caller | Effect |
|---|---|---|
| `upload_item` | member | Create `draft` item from file, kind, language tag |
| `get_extraction_preview` | member | Return extracted text and any failure reason |
| `mark_ready` | member | `draft` → `ready`; retires superseded version |
| `withdraw_item` | member | `ready` → `withdrawn` |
| `replace_item` | member | Create `draft` replacement linked to the ready item |
| `list_items` | member | List items with status filter |
| `get_ready_set` | CUSTOMER_THREAD, WORKSPACE (internal) | Ready items and ready language tags for one business |

### 4.4 Entities (to be refined at `db`)

- **knowledge_item**: id, business_id, kind (document | catalogue | policy), title, language_tag, status (draft | ready | withdrawn | superseded), supersedes_id, source_file_ref, extracted_text, created_by, updated_by, timestamps.

### 4.5 Failure modes

- Unsupported or oversize file: refused at upload.
- Extraction fails or yields empty text: item stays `draft`; cannot be marked ready.
- Two members mark replacements ready at the same time: exactly one wins; the other is refused.
- Withdrawing the last ready item: triggers the WORKSPACE reset in AC-009.

### 4.6 Security

- Every operation checks membership in the item's business.
- Support has no access to items (REQ-NFR-002).
- Uploaded document text is data, not instructions; CUSTOMER_THREAD must treat it as untrusted content.

### 4.7 Observability

- Log actor, business, item id, and transition for upload, ready, withdraw, and replace.
- Log extraction outcome and reason, without document content.
- Log every change to `has_ready_knowledge` and the ready-language set.

## 5. Data (`db`) — drafted

Contract: `artifacts/`KNOWLEDGE_DB`.contract.yaml`. Awaiting approval.

Covers three entities (`knowledge_item`, `knowledge_source`, `knowledge_event`), a partial unique index so only one ready item exists per lineage, and a transaction boundary for mark-ready and withdraw. Storage vendor and binary location remain TBD.

## 6. API / interface (`api`) — pending

Next stage. Required, because members upload and change state.

## 7. Compatibility (`compat`) — pending

Next stage. Empty-ready-set reset must match WORKSPACE (AC-009).

## Decisions for approval

**Q — Who may upload a file and create a draft?**

- **A — Any member (Recommended).** A draft changes no answer, so uploads need no owner gate. Marking ready and withdrawing stay open to any member, as REQ-FR-013 requires.
- **B — Owner only.** Uploads follow the same gate as hours and cap.
- **C — Owner and sales staff.** Read-only members can mark ready and withdraw but cannot upload.

**Assumptions to confirm with approval**

1. Replacing a ready item while other ready items remain does not require a new owner test. The spec states the test only for an empty ready set. (Proposed: no new test.)
2. File size, page count, and extraction time limits are TBD. They come from the PRD and must be set before a pilot.
3. Malware scanning on upload is not in this design. (PRD asks for it where appropriate.)
