from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from pkg.http import get_session
from services.admin.workspace.service import WorkspaceService


def get_workspace(session: Session = Depends(get_session)) -> WorkspaceService:
    return WorkspaceService(session)