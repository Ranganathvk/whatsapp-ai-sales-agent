from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    SALES = "sales"
    MEMBER = "member"


class AssistantState(StrEnum):
    OFF = "off"
    ENABLED = "enabled"
    PAUSED = "paused"


class WorkspaceErrorCode(StrEnum):
    NOT_FOUND = "not_found"
    FORBIDDEN = "forbidden"
    CONFLICT = "conflict"
    VALIDATION = "validation"