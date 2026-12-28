from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.http import register_error_handlers
from services.admin.knowledge.http import create_knowledge_router
from services.admin.workspace.http import create_workspace_router


def create_app(
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if session_factory is not None:
            app.state.session_factory = session_factory
            yield
            return
        engine = create_db_engine(DatabaseSettings(), application_name="admin")
        app.state.session_factory = create_session_factory(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="WhatsApp AI Sales Agent — admin",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.include_router(create_workspace_router())
    app.include_router(create_knowledge_router())
    register_error_handlers(app)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
