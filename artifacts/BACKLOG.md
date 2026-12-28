# Backlog — RAG Core (Notion)

> **Notion project:** [RAG Core — Catalogue & Retrieval](https://app.notion.com/p/43cab87c832f81728c25dca474e3610b)  
> **Tasks DB:** [Backlog tasks](https://app.notion.com/p/43cab87c832f81179c2afe6d672d5c37) (19 tasks, status draft)  
> **Design:** `artifacts/RAG_DESIGN.md` · **Slices:** `artifacts/FEATURE_SLICES.contract.yaml`

Separate from the main [Whatsapp sales agent](https://app.notion.com/p/437ab87c832f80b2b2b7d0f2274fe7da) delivery project.

## Epics

| Epic | Notion | Phase focus |
|------|--------|-------------|
| EPIC-WORKSPACE | [Tenant gates](https://app.notion.com/p/43cab87c832f8118bdb3caad7e3c4d93) | WS |
| EPIC-KNOWLEDGE | [CSV catalogue](https://app.notion.com/p/43cab87c832f813f9ebcc3ab3561a38b) | R0–R1 |
| EPIC-RAG | [Retrieval & LLM](https://app.notion.com/p/43cab87c832f81338205fdfe0f6e3d8f) | R2–R4 |

## Suggested order

1. RAG-WS-T01 → T02  
2. RAG-K-R0-T01 … T05  
3. RAG-K-R1-T01 … T04  
4. RAG-R-R2-T01 → T02  
5. RAG-R-R3-T01 … T04  
6. RAG-R-R4-T01 → T02  

## Traceability

- KNOWLEDGE stories: REQ-FR-002, 012, 013, 014  
- RAG criteria: RAG-001–RAG-012 in `RAG_DESIGN.md`  
- Workspace gates: REQ-NFR-001, REQ-FR-014  

Contract: `artifacts/BACKLOG.contract.yaml`