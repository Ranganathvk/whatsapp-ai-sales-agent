from __future__ import annotations

import sqlite3
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from engine.workspace.database import connect, init_db
from engine.workspace.errors import WorkspaceError
from engine.workspace.service import WorkspaceService
from engine.workspace.types import Role, WorkspaceErrorCode


class CreateBusinessBody(BaseModel):
    name: str = Field(min_length=1)
    timezone: str | None = None


class AddMemberBody(BaseModel):
    user_id: str = Field(min_length=1)
    role: Role


def _map_error(exc: WorkspaceError) -> HTTPException:
    if exc.code == WorkspaceErrorCode.NOT_FOUND:
        return HTTPException(status_code=404, detail=exc.message)
    if exc.code == WorkspaceErrorCode.FORBIDDEN:
        return HTTPException(status_code=403, detail=exc.message)
    if exc.code == WorkspaceErrorCode.CONFLICT:
        return HTTPException(status_code=409, detail=exc.message)
    return HTTPException(status_code=400, detail=exc.message)


def create_app(conn: sqlite3.Connection | None = None) -> FastAPI:
    app = FastAPI(title="Workspace core (S1)", version="0.1.0")
    connection = conn or connect()
    init_db(connection)

    def get_service() -> WorkspaceService:
        return WorkspaceService(connection)

    @app.post("/workspace/businesses")
    def create_business(
        body: CreateBusinessBody,
        actor_user_id: str = Header(alias="X-User-Id"),
        svc: WorkspaceService = Depends(get_service),
    ):
        try:
            return svc.create_business(
                actor_user_id=actor_user_id,
                name=body.name,
                timezone=body.timezone,
            ).to_dict()
        except WorkspaceError as exc:
            raise _map_error(exc) from exc

    @app.get("/workspace/businesses/{business_id}")
    def get_business(
        business_id: str,
        actor_user_id: str = Header(alias="X-User-Id"),
        svc: WorkspaceService = Depends(get_service),
    ):
        try:
            return svc.get_business(business_id=business_id, actor_user_id=actor_user_id).to_dict()
        except WorkspaceError as exc:
            raise _map_error(exc) from exc

    @app.post("/workspace/businesses/{business_id}/members")
    def add_member(
        business_id: str,
        body: AddMemberBody,
        actor_user_id: str = Header(alias="X-User-Id"),
        svc: WorkspaceService = Depends(get_service),
    ):
        try:
            svc.add_member(
                actor_user_id=actor_user_id,
                business_id=business_id,
                member_user_id=body.user_id,
                role=body.role,
            )
            return {"status": "ok"}
        except WorkspaceError as exc:
            raise _map_error(exc) from exc

    return app