from pkg.errors import AppError, ErrorCode

KnowledgeErrorCode = ErrorCode


class KnowledgeError(AppError):
    """Knowledge failure. Mapped to HTTP by the shared app error handler."""
