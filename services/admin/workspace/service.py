from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pkg.ids import parse_uuid
from pkg.models.workspace import AssistantState, Role
from services.admin.workspace.errors import WorkspaceError, WorkspaceErrorCode
from services.admin.workspace.repository import WorkspaceRepository

_NOT_FOUND = WorkspaceError(WorkspaceErrorCode.NOT_FOUND, "business not found")


@dataclass(frozen=True)
class BusinessView:
    id: str
    name: str
    timezone: str | None
    assistant_state: AssistantState
    monthly_reply_cap: int | None
    fallback_language: str | None
    has_ready_knowledge: bool
    owner_test_passed: bool
    extra_escalation_topics: list[str]


class WorkspaceService:
    """Businesses, membership, and tenant isolation."""

    def __init__(self, session: Session) -> None:
        self._repo = WorkspaceRepository(session)

    def create_business(
        self, *, actor_user_id: str, name: str, timezone: str | None = None
    ) -> BusinessView:
        cleaned = name.strip()
        if not cleaned:
            raise WorkspaceError(WorkspaceErrorCode.VALIDATION, "name is required")
        business_id = uuid.uuid4()
        self._repo.insert_business(
            business_id=business_id, name=cleaned, timezone=timezone
        )
        self._repo.insert_membership(
            business_id=business_id, user_id=actor_user_id, role=Role.OWNER
        )
        return self.get_business(
            business_id=str(business_id), actor_user_id=actor_user_id
        )

    def add_member(
        self,
        *,
        actor_user_id: str,
        business_id: str,
        member_user_id: str,
        role: Role,
    ) -> None:
        parsed_id = self._require_owner(actor_user_id, business_id)
        if role == Role.OWNER:
            raise WorkspaceError(
                WorkspaceErrorCode.VALIDATION, "cannot add a second owner"
            )
        if self._repo.membership_role(business_id=parsed_id, user_id=member_user_id):
            raise WorkspaceError(
                WorkspaceErrorCode.CONFLICT, "user already has membership"
            )
        try:
            self._repo.insert_membership(
                business_id=parsed_id, user_id=member_user_id, role=role
            )
        except IntegrityError as exc:
            raise WorkspaceError(
                WorkspaceErrorCode.CONFLICT, "user already has membership"
            ) from exc

    def get_business(self, *, business_id: str, actor_user_id: str) -> BusinessView:
        parsed_id = self._require_member(actor_user_id, business_id)
        row = self._repo.get_business(parsed_id)
        if row is None:
            raise _NOT_FOUND
        return BusinessView(
            id=str(row["id"]),
            name=row["name"],
            timezone=row["timezone"],
            assistant_state=AssistantState(row["assistant_state"]),
            monthly_reply_cap=row["monthly_reply_cap"],
            fallback_language=row["fallback_language"],
            has_ready_knowledge=bool(row["has_ready_knowledge"]),
            owner_test_passed=bool(row["owner_test_passed"]),
            extra_escalation_topics=self._repo.active_escalation_topics(parsed_id),
        )

    def require_member(self, *, actor_user_id: str, business_id: str) -> None:
        """Used by knowledge routes. Non-members get the same error as a missing business."""
        self._require_member(actor_user_id, business_id)

    def set_ready_knowledge_signal(
        self,
        *,
        business_id: str,
        has_ready_knowledge: bool,
        ready_languages: list[str] | None = None,
    ) -> None:
        """Called by knowledge when the ready set changes."""
        _ = ready_languages
        parsed_id = parse_uuid(business_id)
        if parsed_id is None:
            raise _NOT_FOUND
        self._repo.set_ready_knowledge(
            business_id=parsed_id, has_ready_knowledge=has_ready_knowledge
        )

    def assert_mutation_allowed(self, *, actor_user_id: str, business_id: str) -> None:
        self._require_owner(actor_user_id, business_id)

    def _require_member(self, actor_user_id: str, business_id: str) -> uuid.UUID:
        parsed_id = parse_uuid(business_id)
        if parsed_id is None:
            raise _NOT_FOUND
        if self._repo.membership_role(business_id=parsed_id, user_id=actor_user_id) is None:
            raise _NOT_FOUND
        return parsed_id

    def _require_owner(self, actor_user_id: str, business_id: str) -> uuid.UUID:
        parsed_id = parse_uuid(business_id)
        if parsed_id is None:
            raise _NOT_FOUND
        role = self._repo.membership_role(business_id=parsed_id, user_id=actor_user_id)
        if role is None:
            raise _NOT_FOUND
        if role != Role.OWNER:
            raise WorkspaceError(WorkspaceErrorCode.FORBIDDEN, "owner role required")
        return parsed_id
