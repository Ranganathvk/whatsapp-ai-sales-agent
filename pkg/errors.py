"""Shared application errors for HTTP and service layers."""

from __future__ import annotations


class AppError(Exception):
    """Raised when business rules fail; HTTP layer maps to a status code."""

    def __init__(self, code: str, message: str, *, http_status: int = 400) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(message)