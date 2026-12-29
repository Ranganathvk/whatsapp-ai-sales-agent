"""Uvicorn entry point for the admin API."""

from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run(
        "services.admin.app:app",
        host="0.0.0.0",
        port=8000,
        factory=False,
    )


if __name__ == "__main__":
    main()