"""Request-scoped dependencies for the admin FastAPI app."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

import httpx2 as httpx
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session, sessionmaker

from pkg.config import AdminSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.http import ACTOR_HEADER

_engine = None
_factory = None


@lru_cache
def get_settings() -> AdminSettings:
    return AdminSettings()


def _get_session_factory():
    global _engine, _factory
    if _factory is None:
        settings = get_settings()
        _engine = create_db_engine(settings, application_name="admin")
        _factory = create_session_factory(_engine)
    return _factory


def get_db_session() -> Generator[Session, None, None]:
    factory = _get_session_factory()
    with factory.begin() as session:
        yield session


def get_actor_user_id(
    x_user_id: str | None = Header(default=None, alias=ACTOR_HEADER),
) -> str:
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(status_code=401, detail="X-User-Id required")
    return x_user_id.strip()


def get_session_factory() -> sessionmaker[Session]:
    return _get_session_factory()


def get_ingest_http_client() -> Generator[httpx.Client, None, None]:
    with httpx.Client() as client:
        yield client


SessionDep = Depends(get_db_session)
SessionFactoryDep = Depends(get_session_factory)
ActorDep = Depends(get_actor_user_id)
SettingsDep = Depends(get_settings)
IngestHttpClientDep = Depends(get_ingest_http_client)