from pkg.errors import AppError, ErrorCode

WorkspaceErrorCode = ErrorCode


class WorkspaceError(AppError):
    """Workspace failure. Mapped to HTTP by the shared app error handler."""
