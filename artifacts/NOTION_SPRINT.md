# Notion sprint plan (7 sprints × 15 epics)

> Source: `artifacts/NOTION_SPRINT_STRUCTURE.contract.yaml`  
> Project: [Whatsapp sales agent](https://app.notion.com/p/437ab87c832f80b2b2b7d0f2274fe7da)

**V1:** Customer channel is **API** (S5–S6). **WhatsApp only in S7** (epic E7.1).

## Hierarchy to create in Notion

```
Whatsapp sales agent
├── S1 — Workspace foundation
│   ├── E1.1 Tenant & membership
│   └── E1.2 Settings read & cross-business isolation
├── S2 — Workspace assistant policy
│   ├── E2.1 Hours, cap & fallback language
│   └── E2.2 Pause, enable gates & extra escalation
├── S3 — Knowledge ingest
│   ├── E3.1 Upload & file storage
│   └── E3.2 Extract to draft
├── S4 — Knowledge ready set
│   ├── E4.1 Ready lifecycle
│   └── E4.2 Ready set & workspace reset
├── S5 — Conversation API & holds          [Channel: API]
│   ├── E5.1 Thread & message model (API)
│   └── E5.2 Hold paths
├── S6 — Test, answer, handoff & lifecycle  [Channel: API]
│   ├── E6.1 Owner test
│   ├── E6.2 Enable & answer from ready set
│   ├── E6.3 Handoff, human reply & resume
│   ├── E6.4 Leads
│   ├── E6.5 Owner delete
│   └── E6.6 Support read & resume
├── S7 — WhatsApp integration              [Channel: WhatsApp]
│   └── E7.1 WhatsApp integration
└── (reference) Feature slice rollups — keep existing 3 epic pages
```

## Sprint dependency

S1 → S2, S3 → S4 → S5 → S6 → S7 (S5 also needs S2).

## Legacy pages (do not delete)

| Slice | Page |
|-------|------|
| WORKSPACE | [Epic 1](https://app.notion.com/p/437ab87c832f8103acd1cf3cf404d404) |
| KNOWLEDGE | [Epic 2](https://app.notion.com/p/437ab87c832f810d859fc7b47f47e7f5) |
| CUSTOMER_THREAD | [Epic 3](https://app.notion.com/p/437ab87c832f81c992acf6fb5dcf1c98) |

Add a callout on each: *Slice rollup — delivery tracked under S1–S7 below.*

## Suggested epic page template

On each epic subpage:

- **Epic ID** / **Sprint** / **Feature slice** / **Channel** (API or WhatsApp)
- **Outcome** (one sentence from contract YAML)
- **Depends on** (sprint or epic ids)
- **Status** (Backlog)