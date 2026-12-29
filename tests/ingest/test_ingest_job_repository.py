"""Ingest job repository tests (Postgres)."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, make_url, text

from pkg.config import DatabaseSettings
from pkg.db import IngestJobRepository, create_db_engine, create_session_factory
from pkg.models.knowledge import IngestJobStatus
from services.migration.main import main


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


def _insert_business(connection) -> uuid.UUID:
    business_id = uuid.uuid4()
    connection.execute(
        text("INSERT INTO business (id, name) VALUES (:id, 'Shop')"),
        {"id": business_id},
    )
    return business_id


def _insert_draft_item(connection, business_id: uuid.UUID) -> uuid.UUID:
    item_id = uuid.uuid4()
    connection.execute(
        text(
            """
            INSERT INTO knowledge_item (
                id, business_id, lineage_id, kind, title, language_tag, status,
                extraction_status, created_by, updated_by
            ) VALUES (
                :id, :business_id, :lineage_id, 'catalogue', 'catalogue.csv', 'en',
                'draft', 'pending', 'u1', 'u1'
            )
            """
        ),
        {"id": item_id, "business_id": business_id, "lineage_id": item_id},
    )
    return item_id


def test_insert_pending_job(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = IngestJobRepository(session)
        job_id = repo.insert_pending(business_id, item_id, "uploads/x.csv")
        job = repo.get(job_id)

    assert job is not None
    assert job.status == IngestJobStatus.PENDING
    assert job.storage_ref == "uploads/x.csv"
    assert job.attempt_count == 0
    assert job.last_error is None


def test_claim_and_complete_happy_path(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = IngestJobRepository(session)
        job_id = repo.insert_pending(business_id, item_id, "uploads/a.csv")
        assert repo.try_claim(job_id) is True
        assert repo.try_claim(job_id) is False
        assert repo.mark_succeeded(job_id) is True
        assert repo.mark_succeeded(job_id) is True
        job = repo.get(job_id)

    assert job is not None
    assert job.status == IngestJobStatus.SUCCEEDED
    assert job.attempt_count == 1


def test_claim_after_terminal_states_is_safe(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = IngestJobRepository(session)
        job_id = repo.insert_pending(business_id, item_id, "uploads/b.csv")
        assert repo.try_claim(job_id) is True
        assert repo.mark_succeeded(job_id) is True
        assert repo.try_claim(job_id) is False

    with engine.begin() as connection:
        item_id_failed = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = IngestJobRepository(session)
        job_id = repo.insert_pending(
            business_id, item_id_failed, "uploads/c.csv"
        )
        assert repo.try_claim(job_id) is True
        assert repo.mark_failed(job_id, "parse blew up") is True
        assert repo.mark_failed(job_id, "parse blew up") is True
        assert repo.try_claim(job_id) is False
        job = repo.get(job_id)

    assert job is not None
    assert job.status == IngestJobStatus.FAILED
    assert job.last_error == "parse blew up"