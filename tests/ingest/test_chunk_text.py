"""Chunk text builder tests."""

from __future__ import annotations

from pkg.models.knowledge import CatalogueItemRow
from services.ingest.chunk_text import build_chunk_texts


def _sample_row(**overrides: object) -> CatalogueItemRow:
    base = {
        "external_item_id": "ABH-001",
        "item_type": "product",
        "name": "Serum",
        "category": "Skincare",
        "price_or_fee": "1499",
        "size_or_duration": "30ml",
        "target_audience": "Brides",
        "description": "Short copy",
        "key_details": "Gold",
        "source_url": "https://example.com/p/1",
    }
    base.update(overrides)
    return CatalogueItemRow.model_validate(base)


def test_single_chunk_includes_labelled_fields() -> None:
    chunks = build_chunk_texts(_sample_row())
    assert len(chunks) == 1
    text = chunks[0]
    assert "[ABH-001] Product: Serum" in text
    assert "Category: Skincare" in text
    assert "Description: Short copy" in text
    assert "https://example.com/p/1" in text


def test_oversized_description_splits_into_multiple_chunks() -> None:
    long_desc = "x" * 1200
    chunks = build_chunk_texts(_sample_row(description=long_desc), max_chars=900)
    assert len(chunks) >= 2
    combined = "".join(chunks)
    assert "x" in combined
    assert all(len(chunk) <= 900 for chunk in chunks)
    assert chunks[0].startswith("[ABH-001]")


def test_no_description_returns_prefix_only() -> None:
    chunks = build_chunk_texts(_sample_row(description=None))
    assert len(chunks) == 1
    assert "Description:" not in chunks[0]