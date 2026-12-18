from engine.workspace.types import WorkspaceErrorCode


class WorkspaceError(Exception):
    def __init__(self, code: WorkspaceErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)