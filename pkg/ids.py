"""UUID parsing helpers for path and query parameters."""

from __future__ import annotations

import uuid


def parse_uuid(value: str, *, field: str = "id") -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ValueError(f"invalid {field}: {value}") from exc