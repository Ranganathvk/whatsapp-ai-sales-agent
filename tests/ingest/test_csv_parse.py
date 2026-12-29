"""CSV catalogue parser tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from services.ingest.csv import clean_description, parse_catalogue_csv

HEADER = (
    "item_id,item_type,name,category,price_or_fee,size_or_duration,"
    "target_audience,description,key_details,source_url\n"
)

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_header_mismatch_reports_missing_columns() -> None:
    csv_text = "item_id,name\nABH-001,Serum\n"
    result = parse_catalogue_csv(csv_text)
    assert result.rows == []
    assert result.report.rows_ok == 0
    assert result.report.errors[0].row_number == 1
    assert "item_type" in result.report.errors[0].message


def test_tem_id_header_alias_maps_item_id() -> None:
    csv_text = HEADER.replace("item_id", "tem_id") + (
        "ABH-001,Product,Serum,Skincare,1499,30ml,All,Desc,Key,https://x.test\n"
    )
    result = parse_catalogue_csv(csv_text)
    assert result.report.rows_ok == 1
    assert result.rows[0].external_item_id == "ABH-001"


def test_bad_item_type_skipped_and_reported() -> None:
    csv_text = HEADER + (
        "ABH-001,Webinar,Serum,Skincare,1499,30ml,All,Desc,Key,\n"
        "ABH-002,Product,OK,Skincare,1499,30ml,All,Desc,Key,\n"
    )
    result = parse_catalogue_csv(csv_text)
    assert result.report.rows_total == 2
    assert result.report.rows_ok == 1
    assert result.report.rows_skipped == 1
    assert result.rows[0].external_item_id == "ABH-002"
    assert any("item_type" in err.message for err in result.report.errors)


def test_duplicate_external_item_id_in_file_is_row_error() -> None:
    csv_text = HEADER + (
        "ABH-001,Product,One,Skincare,1,1,All,Desc,Key,\n"
        "ABH-001,Product,Two,Skincare,2,2,All,Desc,Key,\n"
    )
    result = parse_catalogue_csv(csv_text)
    assert result.report.rows_ok == 1
    assert result.rows[0].name == "One"
    assert any("duplicate" in err.message for err in result.report.errors)


def test_missing_item_id_skipped() -> None:
    csv_text = HEADER + ",Product,Serum,Skincare,1499,30ml,All,Desc,Key,\n"
    result = parse_catalogue_csv(csv_text)
    assert result.report.rows_ok == 0
    assert any("item_id" in err.message for err in result.report.errors)


def test_emoji_and_hashtag_stripped_from_description() -> None:
    raw = "Hello #sale 🎉 world"
    assert clean_description(raw) == "Hello world"


def test_extra_column_in_header_and_trailing_values_are_ignored() -> None:
    header_with_extra = HEADER.rstrip("\n") + ",warehouse_notes\n"
    csv_text = header_with_extra + (
        "ABH-001,Product,Serum,Skincare,1499,30ml,All,Desc,Key,https://x.test,"
        "should not affect parse,EXTRA_TAIL\n"
    )
    result = parse_catalogue_csv(csv_text)
    assert result.report.rows_ok == 1
    assert result.report.rows_skipped == 0
    row = result.rows[0]
    assert row.external_item_id == "ABH-001"
    assert row.name == "Serum"
    assert row.source_url == "https://x.test"


def test_parse_trims_fields_and_normalises_item_type() -> None:
    csv_text = HEADER + " ABH-001 , Product , Serum ,Skincare,1499,,, plain ,,\n"
    result = parse_catalogue_csv(csv_text)
    row = result.rows[0]
    assert row.external_item_id == "ABH-001"
    assert row.name == "Serum"
    assert row.description == "plain"


def test_ingest_parse_modules_have_no_db_or_llm_imports() -> None:
    """Task 4: parse/chunk stay pure (DB lives in pkg.db.knowledge_repository)."""
    ingest_dir = _REPO_ROOT / "services" / "ingest"
    forbidden = ("sqlalchemy", "psycopg", "openai", "google", "fastapi")
    for name in ("csv.py", "chunk_text.py"):
        path = ingest_dir / name
        text = path.read_text(encoding="utf-8").lower()
        for dep in forbidden:
            assert dep not in text, f"{path.name} must not reference {dep}"