"""FastAPI shell for the ingest service (health + internal job routes)."""

from __future__ import annotations

from fastapi import FastAPI

from pkg.http import register_exception_handlers
from services.ingest import http as ingest_http


def create_app() -> FastAPI:
    app = FastAPI(title="WhatsApp AI Sales Agent — Ingest")
    register_exception_handlers(app)
    app.include_router(ingest_http.router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()