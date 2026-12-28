from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Role(StrEnum):
    OWNER = "owner"
    SALES = "sales"
    MEMBER = "member"


class AssistantState(StrEnum):
    OFF = "off"
    ENABLED = "enabled"
    PAUSED = "paused"


class CreateBusinessBody(BaseModel):
    name: str = Field(min_length=1)
    timezone: str | None = None


class AddMemberBody(BaseModel):
    user_id: str = Field(min_length=1)
    role: Role


class BusinessResponse(BaseModel):
    id: str
    name: str
    timezone: str | None
    assistant_state: AssistantState
    monthly_reply_cap: int | None
    fallback_language: str | None
    has_ready_knowledge: bool
    owner_test_passed: bool
    extra_escalation_topics: list[str]
