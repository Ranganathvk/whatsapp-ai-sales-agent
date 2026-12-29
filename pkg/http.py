"""FastAPI helpers: actor header and shared exception handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from pkg.db.workspace import MembershipRequiredError
from pkg.errors import AppError

ACTOR_HEADER = "X-User-Id"
INGEST_INTERNAL_TOKEN_HEADER = "X-Ingest-Internal-Token"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(MembershipRequiredError)
    async def _membership_required(
        _request: Request, _exc: MembershipRequiredError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "Not found"})

    @app.exception_handler(AppError)
    async def _app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status,
            content={"detail": exc.message, "code": exc.code},
        )