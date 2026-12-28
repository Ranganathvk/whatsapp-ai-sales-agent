"""RAG answer API models (RAG_DESIGN §7.2, SPEC V1)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator


class RagOutcome(StrEnum):
    ANSWER = "answer"
    LIMIT = "limit"
    HANDOFF = "handoff"


class RagAnswerRequest(BaseModel):
    question: str = Field(min_length=1)
    customer_language: str | None = Field(default=None, min_length=2, max_length=16)


class Citation(BaseModel):
    """Chunk metadata returned to clients (RAG-012)."""

    chunk_id: str
    external_item_id: str | None = None
    source_url: str | None = None
    name: str | None = None
    category: str | None = None
    item_type: str | None = None


class RagAnswerResponse(BaseModel):
    outcome: RagOutcome
    answer_text: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    reason: str | None = None

    @model_validator(mode="after")
    def answer_outcome_needs_text(self) -> RagAnswerResponse:
        if self.outcome == RagOutcome.ANSWER and not (self.answer_text and self.answer_text.strip()):
            raise ValueError("answer_text is required when outcome is answer")
        return self


class LlmStructuredAnswer(BaseModel):
    """JSON shape from the LLM before citation validation (§7.2)."""

    outcome: RagOutcome
    answer_text: str = ""
    citation_chunk_ids: list[str] = Field(default_factory=list)
    reason: str | None = None

    @field_validator("outcome", mode="before")
    @classmethod
    def coerce_known_outcome(cls, value: object) -> object:
        if isinstance(value, str) and value.strip().lower() in {"answer", "limit", "handoff"}:
            return value.strip().lower()
        return value