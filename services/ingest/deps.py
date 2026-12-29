"""Request-scoped dependencies for the ingest FastAPI app."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from pkg.config import IngestHttpSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.http import INGEST_INTERNAL_TOKEN_HEADER

_engine = None
_factory = None

INTERNAL_JOB_ACTOR = "ingest-internal"


@lru_cache
def get_settings() -> IngestHttpSettings:
    return IngestHttpSettings()


def _get_session_factory():
    global _engine, _factory
    if _factory is None:
        settings = get_settings()
        _engine = create_db_engine(settings, application_name="ingest")
        _factory = create_session_factory(_engine)
    return _factory


def get_db_session() -> Generator[Session, None, None]:
    factory = _get_session_factory()
    with factory.begin() as session:
        yield session


def verify_ingest_internal_token(
    x_ingest_internal_token: str | None = Header(
        default=None, alias=INGEST_INTERNAL_TOKEN_HEADER
    ),
    settings: IngestHttpSettings = Depends(get_settings),
) -> None:
    expected = settings.ingest_internal_token.get_secret_value()
    if not x_ingest_internal_token or x_ingest_internal_token != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")


SessionDep = Depends(get_db_session)
InternalAuthDep = Depends(verify_ingest_internal_token)
SettingsDep = Depends(get_settings)