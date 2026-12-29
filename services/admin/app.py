"""FastAPI application factory for the admin service."""

from __future__ import annotations

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse

from pkg.http import register_exception_handlers
from services.admin.knowledge import http as knowledge_http
from services.admin.knowledge.service import (
    CatalogueItemNotFoundError,
    KnowledgeItemNotFoundError,
)
from services.admin.workspace import http as workspace_http

_health = APIRouter(tags=["health"])


@_health.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def create_app() -> FastAPI:
    app = FastAPI(title="WhatsApp AI Sales Agent — Admin")
    register_exception_handlers(app)

    @app.exception_handler(KnowledgeItemNotFoundError)
    async def _knowledge_item_not_found(
        _request: Request, _exc: KnowledgeItemNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "Not found"})

    @app.exception_handler(CatalogueItemNotFoundError)
    async def _catalogue_item_not_found(
        _request: Request, _exc: CatalogueItemNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    app.include_router(_health)
    app.include_router(workspace_http.router)
    app.include_router(knowledge_http.router)
    return app


app = create_app()