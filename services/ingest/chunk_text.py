"""Deterministic chunk_text from catalogue rows (RAG_DESIGN §4.3, §5)."""

from __future__ import annotations

from pkg.models.knowledge import CatalogueItemRow

DEFAULT_MAX_CHUNK_CHARS = 900


def _optional_part(label: str, value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    return f"{label}: {trimmed}"


def _prefix(row: CatalogueItemRow) -> str:
    type_label = row.item_type.value.capitalize()
    parts = [f"[{row.external_item_id}] {type_label}: {row.name}"]
    for label, value in (
        ("Category", row.category),
        ("Price", row.price_or_fee),
        ("Size/Duration", row.size_or_duration),
        ("Audience", row.target_audience),
        ("Details", row.key_details),
        ("Source", row.source_url),
    ):
        segment = _optional_part(label, value)
        if segment:
            parts.append(segment)
    return " | ".join(parts)


def build_chunk_texts(
    row: CatalogueItemRow,
    *,
    max_chars: int = DEFAULT_MAX_CHUNK_CHARS,
) -> list[str]:
    """One chunk per row; split description only when text exceeds ``max_chars``."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")

    prefix = _prefix(row)
    description = (row.description or "").strip()

    if not description:
        return [prefix]

    sep = " | Description: "
    full = prefix + sep + description
    if len(full) <= max_chars:
        return [full]

    head = prefix + sep
    if len(head) >= max_chars:
        return [full[:max_chars]]

    budget = max_chars - len(head)
    chunks: list[str] = []
    offset = 0
    while offset < len(description):
        piece = description[offset : offset + budget]
        chunks.append(head + piece)
        offset += budget
    return chunks