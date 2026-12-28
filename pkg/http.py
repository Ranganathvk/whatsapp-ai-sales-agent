from __future__ import annotations

from collections.abc import Iterator

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from pkg.errors import HTTP_STATUS, AppError


def get_session(request: Request) -> Iterator[Session]:
    """One transaction per request. Commit on success, roll back on error."""
    factory = request.app.state.session_factory
    with factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def get_actor_user_id(actor_user_id: str = Header(alias="X-User-Id")) -> str:
    return actor_user_id


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=HTTP_STATUS[exc.code],
            content={"detail": exc.message},
        )
