from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from pkg.config import DatabaseSettings


def create_db_engine(settings: DatabaseSettings, *, application_name: str) -> Engine:
    """Create the pooled engine. Call once per process and dispose it on shutdown."""
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": settings.db_connect_timeout_seconds,
            "application_name": application_name,
        },
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Use one session per request.

    `with factory.begin() as session:` commits on success and rolls back on error.
    """
    return sessionmaker(bind=engine, expire_on_commit=False)
