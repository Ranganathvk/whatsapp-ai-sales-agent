from __future__ import annotations

import uuid


def parse_uuid(value: str) -> uuid.UUID | None:
    """Return a UUID, or None when the value is not a valid id.

    Callers treat None as not found so a malformed id cannot be distinguished
    from a missing row.
    """
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None
