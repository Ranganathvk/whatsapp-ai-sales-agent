"""Admin API process.

    python -m services.admin.main
"""

from __future__ import annotations

import uvicorn

from services.admin.app import create_app

app = create_app()


def main() -> None:
    uvicorn.run("services.admin.main:app", host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
