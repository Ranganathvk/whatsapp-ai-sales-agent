"""Workspace HTTP routes (membership stub until real auth)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from pkg.db.workspace import require_member
from services.admin.deps import ActorDep, SessionDep

router = APIRouter(tags=["workspace"])


@router.get("/workspace/businesses/{business_id}")
def get_business_for_member(
    business_id: uuid.UUID,
    session: Session = SessionDep,
    actor_user_id: str = ActorDep,
) -> dict[str, str]:
    """Membership gate: non-members get 404 (same as unknown business)."""
    require_member(session, business_id, actor_user_id)
    row = session.execute(
        text("SELECT name FROM business WHERE id = :id"),
        {"id": business_id},
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    return {"id": str(business_id), "name": row[0]}