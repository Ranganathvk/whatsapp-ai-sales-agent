"""Workspace membership checks (tenant gate for business-scoped work)."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

_MEMBERSHIP_EXISTS = text(
    """
    SELECT 1 FROM membership
    WHERE business_id = :business_id AND user_id = :user_id
    LIMIT 1
    """
)


class MembershipRequiredError(LookupError):
    """Actor is not a member of the business (HTTP layer maps to 404)."""


def require_member(
    session: Session, business_id: uuid.UUID, actor_user_id: str
) -> None:
    if session.scalar(
        _MEMBERSHIP_EXISTS,
        {"business_id": business_id, "user_id": actor_user_id},
    ) is None:
        raise MembershipRequiredError(f"no membership for business {business_id}")