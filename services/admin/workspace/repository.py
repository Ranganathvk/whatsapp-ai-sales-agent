from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from pkg.models.workspace import Role


class WorkspaceRepository:
    """SQL for workspace tables. No authorization and no HTTP."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def insert_business(
        self, *, business_id: uuid.UUID, name: str, timezone: str | None
    ) -> None:
        self._session.execute(
            text(
                """
                INSERT INTO business (id, name, timezone, assistant_state)
                VALUES (:id, :name, :timezone, 'off')
                """
            ),
            {"id": business_id, "name": name, "timezone": timezone},
        )

    def insert_membership(
        self, *, business_id: uuid.UUID, user_id: str, role: Role
    ) -> None:
        self._session.execute(
            text(
                """
                INSERT INTO membership (business_id, user_id, role)
                VALUES (:business_id, :user_id, :role)
                """
            ),
            {"business_id": business_id, "user_id": user_id, "role": role.value},
        )

    def membership_role(self, *, business_id: uuid.UUID, user_id: str) -> Role | None:
        role = self._session.execute(
            text(
                """
                SELECT role FROM membership
                WHERE business_id = :business_id AND user_id = :user_id
                """
            ),
            {"business_id": business_id, "user_id": user_id},
        ).scalar_one_or_none()
        return None if role is None else Role(role)

    def get_business(self, business_id: uuid.UUID) -> dict | None:
        row = (
            self._session.execute(
                text(
                    """
                    SELECT
                        id, name, timezone, assistant_state, monthly_reply_cap,
                        fallback_language, has_ready_knowledge, owner_test_passed
                    FROM business
                    WHERE id = :id
                    """
                ),
                {"id": business_id},
            )
            .mappings()
            .first()
        )
        return None if row is None else dict(row)

    def active_escalation_topics(self, business_id: uuid.UUID) -> list[str]:
        rows = self._session.execute(
            text(
                """
                SELECT topic FROM extra_escalation_rule
                WHERE business_id = :business_id AND active = true
                ORDER BY topic
                """
            ),
            {"business_id": business_id},
        )
        return [row[0] for row in rows]

    def set_ready_knowledge(
        self, *, business_id: uuid.UUID, has_ready_knowledge: bool
    ) -> None:
        if has_ready_knowledge:
            self._session.execute(
                text(
                    "UPDATE business SET has_ready_knowledge = true WHERE id = :id"
                ),
                {"id": business_id},
            )
            return
        self._session.execute(
            text(
                """
                UPDATE business
                SET has_ready_knowledge = false,
                    owner_test_passed = false,
                    assistant_state = 'off'
                WHERE id = :id
                """
            ),
            {"id": business_id},
        )
