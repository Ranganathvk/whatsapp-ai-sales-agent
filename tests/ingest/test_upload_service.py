"""Catalogue upload service tests (Postgres + tmp upload dir)."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, make_url, text

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.db.knowledge_repository import KnowledgeRepository
from pkg.db.workspace import MembershipRequiredError
from services.ingest.csv import parse_catalogue_csv
from services.ingest.service import (
    IngestJobNotFoundError,
    _persist_catalogue_parse,
    process_ingest_job,
    stage_catalogue_upload,
    upload_catalogue_csv,
)
from services.migration.main import main

_CSV_HEADER = (
    "item_id,item_type,name,category,price_or_fee,size_or_duration,"
    "target_audience,description,key_details,source_url\n"
)


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    server_url = os.environ.get("TEST_DATABASE_URL")
    if not server_url:
        pytest.skip("TEST_DATABASE_URL is not set")
    admin_url = make_url(server_url).set(drivername="postgresql+psycopg")
    name = f"test_{uuid.uuid4().hex}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = admin_url.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", url)
    test_engine = create_db_engine(DatabaseSettings(), application_name="tests")
    assert main(["upgrade"]) == 0
    try:
        yield test_engine
    finally:
        test_engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


def _seed_member(engine: Engine, user_id: str = "user-1") -> uuid.UUID:
    business_id = uuid.uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO business (id, name) VALUES (:id, 'Shop')"),
            {"id": business_id},
        )
        connection.execute(
            text(
                "INSERT INTO membership (business_id, user_id, role) "
                "VALUES (:b, :u, 'owner')"
            ),
            {"b": business_id, "u": user_id},
        )
    return business_id


def test_stage_leaves_draft_pending_job_and_no_catalogue_rows(
    engine: Engine, tmp_path: Path
) -> None:
    business_id = _seed_member(engine)
    csv_bytes = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")

    factory = create_session_factory(engine)
    with factory.begin() as session:
        result = stage_catalogue_upload(
            session,
            business_id=business_id,
            actor_user_id="user-1",
            original_name="products.csv",
            file_bytes=csv_bytes,
            language_tag="en",
            upload_root=tmp_path / "uploads",
            max_upload_bytes=5 * 1024 * 1024,
        )

    with engine.connect() as connection:
        item = connection.execute(
            text(
                """
                SELECT status, extraction_status
                FROM knowledge_item WHERE id = :id AND business_id = :b
                """
            ),
            {"id": result.knowledge_item_id, "b": business_id},
        ).one()
        job_status = connection.scalar(
            text("SELECT status FROM ingest_job WHERE id = :id"),
            {"id": result.job_id},
        )
        catalogue_count = connection.scalar(
            text(
                "SELECT count(*) FROM catalogue_item "
                "WHERE knowledge_item_id = :id AND business_id = :b"
            ),
            {"id": result.knowledge_item_id, "b": business_id},
        )
        event_types = connection.scalars(
            text(
                "SELECT event_type FROM knowledge_event "
                "WHERE knowledge_item_id = :id ORDER BY id"
            ),
            {"id": result.knowledge_item_id},
        ).all()

    assert item.status == "draft"
    assert item.extraction_status == "pending"
    assert job_status == "pending"
    assert catalogue_count == 0
    assert event_types == ["uploaded"]
    assert (tmp_path / "uploads" / result.storage.storage_ref).is_file()


def test_stage_rejects_non_member(engine: Engine, tmp_path: Path) -> None:
    business_id = _seed_member(engine, user_id="owner-only")
    csv_bytes = (_CSV_HEADER + "ABH-001,Product,Serum,,,,,,,\n").encode("utf-8")

    factory = create_session_factory(engine)
    with pytest.raises(MembershipRequiredError):
        with factory.begin() as session:
            stage_catalogue_upload(
                session,
                business_id=business_id,
                actor_user_id="intruder",
                original_name="products.csv",
                file_bytes=csv_bytes,
                language_tag="en",
                upload_root=tmp_path / "uploads",
                max_upload_bytes=5 * 1024 * 1024,
            )


def test_stage_then_process_matches_upload_parse_report(
    engine: Engine, tmp_path: Path
) -> None:
    business_id = _seed_member(engine)
    csv_bytes = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
        + "ABH-002,Product,,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")
    upload_root = tmp_path / "uploads"
    factory = create_session_factory(engine)

    with factory.begin() as session:
        staged = stage_catalogue_upload(
            session,
            business_id=business_id,
            actor_user_id="user-1",
            original_name="products.csv",
            file_bytes=csv_bytes,
            language_tag="en",
            upload_root=upload_root,
            max_upload_bytes=5 * 1024 * 1024,
        )

    with factory.begin() as session:
        processed = process_ingest_job(
            session,
            staged.job_id,
            actor_user_id="user-1",
            upload_root=upload_root,
        )

    assert processed.parse_report.rows_total == 2
    assert processed.parse_report.rows_ok == 1
    assert processed.parse_report.rows_skipped == 1
    assert processed.idempotent is False

    with engine.connect() as connection:
        extraction_status = connection.scalar(
            text(
                "SELECT extraction_status FROM knowledge_item WHERE id = :id"
            ),
            {"id": staged.knowledge_item_id},
        )
        job_status = connection.scalar(
            text("SELECT status FROM ingest_job WHERE id = :id"),
            {"id": staged.job_id},
        )
        catalogue_count = connection.scalar(
            text(
                "SELECT count(*) FROM catalogue_item WHERE knowledge_item_id = :id"
            ),
            {"id": staged.knowledge_item_id},
        )
        event_types = connection.scalars(
            text(
                "SELECT event_type FROM knowledge_event "
                "WHERE knowledge_item_id = :id ORDER BY id"
            ),
            {"id": staged.knowledge_item_id},
        ).all()

    assert extraction_status == "ok"
    assert job_status == "succeeded"
    assert catalogue_count == 1
    assert event_types == ["uploaded", "parse_ok"]


def test_process_succeeded_job_twice_does_not_duplicate_catalogue_rows(
    engine: Engine, tmp_path: Path
) -> None:
    business_id = _seed_member(engine)
    csv_bytes = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")
    upload_root = tmp_path / "uploads"
    factory = create_session_factory(engine)

    with factory.begin() as session:
        staged = stage_catalogue_upload(
            session,
            business_id=business_id,
            actor_user_id="user-1",
            original_name="products.csv",
            file_bytes=csv_bytes,
            language_tag="en",
            upload_root=upload_root,
            max_upload_bytes=5 * 1024 * 1024,
        )

    with factory.begin() as session:
        process_ingest_job(
            session,
            staged.job_id,
            actor_user_id="user-1",
            upload_root=upload_root,
        )

    with factory.begin() as session:
        again = process_ingest_job(
            session,
            staged.job_id,
            actor_user_id="user-1",
            upload_root=upload_root,
        )

    assert again.idempotent is True
    with engine.connect() as connection:
        catalogue_count = connection.scalar(
            text(
                "SELECT count(*) FROM catalogue_item WHERE knowledge_item_id = :id"
            ),
            {"id": staged.knowledge_item_id},
        )
        parse_events = connection.scalar(
            text(
                "SELECT count(*) FROM knowledge_event "
                "WHERE knowledge_item_id = :id AND event_type = 'parse_ok'"
            ),
            {"id": staged.knowledge_item_id},
        )
    assert catalogue_count == 1
    assert parse_events == 1


def test_reparse_upserts_same_csv_row_without_duplicating_rows(
    engine: Engine, tmp_path: Path
) -> None:
    """Second parse for same upload updates rows in place; CSV omit does not delete."""
    business_id = _seed_member(engine)
    upload_root = tmp_path / "uploads"
    factory = create_session_factory(engine)
    csv_initial = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
        + "ABH-002,Product,Cream,Skincare,499,50ml,All,Desc2,Key2,https://ex.com\n"
    ).encode("utf-8")

    with factory.begin() as session:
        staged = stage_catalogue_upload(
            session,
            business_id=business_id,
            actor_user_id="user-1",
            original_name="products.csv",
            file_bytes=csv_initial,
            language_tag="en",
            upload_root=upload_root,
            max_upload_bytes=5 * 1024 * 1024,
        )
        process_ingest_job(
            session,
            staged.job_id,
            actor_user_id="user-1",
            upload_root=upload_root,
        )

    csv_revised = (
        _CSV_HEADER
        + "ABH-001,Product,Serum v2,Skincare,899,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")
    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        parsed = parse_catalogue_csv(csv_revised)
        _persist_catalogue_parse(
            repo,
            business_id=business_id,
            knowledge_item_id=staged.knowledge_item_id,
            actor_user_id="user-1",
            parsed=parsed,
        )

    with engine.connect() as connection:
        catalogue_count = connection.scalar(
            text(
                "SELECT count(*) FROM catalogue_item WHERE knowledge_item_id = :id"
            ),
            {"id": staged.knowledge_item_id},
        )
        row_one = connection.execute(
            text(
                "SELECT name FROM catalogue_item "
                "WHERE knowledge_item_id = :id AND external_item_id = 'ABH-001'"
            ),
            {"id": staged.knowledge_item_id},
        ).scalar_one()
        row_two = connection.scalar(
            text(
                "SELECT 1 FROM catalogue_item "
                "WHERE knowledge_item_id = :id AND external_item_id = 'ABH-002'"
            ),
            {"id": staged.knowledge_item_id},
        )
    assert catalogue_count == 2
    assert row_one == "Serum v2"
    assert row_two == 1


def test_process_unknown_job_raises(engine: Engine, tmp_path: Path) -> None:
    factory = create_session_factory(engine)
    with pytest.raises(IngestJobNotFoundError):
        with factory.begin() as session:
            process_ingest_job(
                session,
                uuid.uuid4(),
                actor_user_id="user-1",
                upload_root=tmp_path / "uploads",
            )


def test_upload_creates_item_source_rows_and_parse_report(
    engine: Engine, tmp_path: Path
) -> None:
    business_id = _seed_member(engine)
    csv_bytes = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
        + "ABH-002,Product,,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")

    factory = create_session_factory(engine)
    with factory.begin() as session:
        result = upload_catalogue_csv(
            session,
            business_id=business_id,
            actor_user_id="user-1",
            original_name="products.csv",
            file_bytes=csv_bytes,
            language_tag="en",
            upload_root=tmp_path / "uploads",
            max_upload_bytes=5 * 1024 * 1024,
        )

    assert result.parse_report.rows_total == 2
    assert result.parse_report.rows_ok == 1
    assert result.parse_report.rows_skipped == 1
    assert len(result.parse_report.errors) == 1
    assert result.parse_report.errors[0].row_number >= 2

    with engine.connect() as connection:
        item = connection.execute(
            text(
                """
                SELECT kind, status, extraction_status, language_tag
                FROM knowledge_item WHERE id = :id AND business_id = :b
                """
            ),
            {"id": result.knowledge_item_id, "b": business_id},
        ).one()
        source_count = connection.scalar(
            text(
                "SELECT count(*) FROM knowledge_source "
                "WHERE knowledge_item_id = :id AND business_id = :b"
            ),
            {"id": result.knowledge_item_id, "b": business_id},
        )
        catalogue_count = connection.scalar(
            text(
                "SELECT count(*) FROM catalogue_item "
                "WHERE knowledge_item_id = :id AND business_id = :b"
            ),
            {"id": result.knowledge_item_id, "b": business_id},
        )
        event_types = connection.scalars(
            text(
                "SELECT event_type FROM knowledge_event "
                "WHERE knowledge_item_id = :id ORDER BY id"
            ),
            {"id": result.knowledge_item_id},
        ).all()
        job_status = connection.scalar(
            text(
                "SELECT status FROM ingest_job WHERE knowledge_item_id = :id"
            ),
            {"id": result.knowledge_item_id},
        )

    assert item.kind == "catalogue"
    assert item.status == "draft"
    assert item.extraction_status == "ok"
    assert item.language_tag == "en"
    assert source_count == 1
    assert catalogue_count == 1
    assert event_types == ["uploaded", "parse_ok"]
    assert (tmp_path / "uploads" / result.storage.storage_ref).is_file()
    assert job_status == "succeeded"


def test_upload_all_invalid_rows_marks_extraction_failed(
    engine: Engine, tmp_path: Path
) -> None:
    business_id = _seed_member(engine)
    csv_bytes = (_CSV_HEADER + "ABH-001,Webinar,Serum,,,,,,,\n").encode("utf-8")

    factory = create_session_factory(engine)
    with factory.begin() as session:
        result = upload_catalogue_csv(
            session,
            business_id=business_id,
            actor_user_id="user-1",
            original_name="bad.csv",
            file_bytes=csv_bytes,
            language_tag="en",
            upload_root=tmp_path / "uploads",
            max_upload_bytes=5 * 1024 * 1024,
        )

    assert result.parse_report.rows_ok == 0
    with engine.connect() as connection:
        extraction_status = connection.scalar(
            text(
                "SELECT extraction_status FROM knowledge_item WHERE id = :id"
            ),
            {"id": result.knowledge_item_id},
        )
        event_types = connection.scalars(
            text(
                "SELECT event_type FROM knowledge_event "
                "WHERE knowledge_item_id = :id ORDER BY id"
            ),
            {"id": result.knowledge_item_id},
        ).all()
    assert extraction_status == "failed"
    assert event_types == ["uploaded", "parse_failed"]


def test_upload_rejects_non_member(engine: Engine, tmp_path: Path) -> None:
    business_id = _seed_member(engine, user_id="owner-only")
    csv_bytes = (
        _CSV_HEADER + "ABH-001,Product,Serum,,,,,,,\n"
    ).encode("utf-8")

    factory = create_session_factory(engine)
    with pytest.raises(MembershipRequiredError):
        with factory.begin() as session:
            upload_catalogue_csv(
                session,
                business_id=business_id,
                actor_user_id="intruder",
                original_name="products.csv",
                file_bytes=csv_bytes,
                language_tag="en",
                upload_root=tmp_path / "uploads",
                max_upload_bytes=5 * 1024 * 1024,
            )