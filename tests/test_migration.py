"""Migration job tests.

Tests that need Postgres run only when TEST_DATABASE_URL is set. Each one gets its
own temporary database, so nothing in the target database is touched.
"""

from __future__ import annotations

import importlib.util
import os
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import Engine, create_engine, inspect, make_url, text
from sqlalchemy.exc import IntegrityError

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from services.migration.main import ADVISORY_LOCK_KEY, main

_VERSIONS_DIR = Path(__file__).resolve().parents[1] / "services" / "migration" / "versions"
_EXPECTED_REVISION_CHAIN = ("0001", "0002", "0003", "0004")


def _load_revision_metadata(path: Path) -> tuple[str, str | None]:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    down = getattr(module, "down_revision", None)
    return module.revision, down


def test_migration_revision_chain_includes_0001_through_0004() -> None:
    """Revision chain must include workspace, knowledge, catalogue RAG, and ingest_job."""
    by_revision: dict[str, Path] = {}
    for revision in _EXPECTED_REVISION_CHAIN:
        matches = list(_VERSIONS_DIR.glob(f"{revision}_*.py"))
        assert len(matches) == 1, f"missing or duplicate migration file for {revision}"
        by_revision[revision] = matches[0]

    previous: str | None = None
    for revision in _EXPECTED_REVISION_CHAIN:
        rev_id, down_revision = _load_revision_metadata(by_revision[revision])
        assert rev_id == revision
        assert down_revision == previous
        previous = revision


TABLES = {
    "business",
    "membership",
    "stated_hours_window",
    "extra_escalation_rule",
    "knowledge_item",
    "knowledge_chunk",
    "knowledge_source",
    "knowledge_event",
    "catalogue_item",
    "ingest_job",
}


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    """An empty temporary database, which DATABASE_URL also points to."""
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
    try:
        yield test_engine
    finally:
        test_engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


def _revision(engine: Engine) -> str | None:
    with engine.connect() as connection:
        return connection.scalar(text("SELECT version_num FROM alembic_version"))


def _insert_ready_item(connection, business_id: str, lineage_id: str, text_value: str | None) -> str:
    item_id = str(uuid.uuid4())
    connection.execute(
        text(
            """
            INSERT INTO knowledge_item (
                id, business_id, lineage_id, kind, title, language_tag, status,
                extraction_status, extracted_text, created_by, updated_by
            ) VALUES (:id, :business, :lineage, 'policy', 'Returns', 'en', 'ready',
                      'ok', :text, 'u1', 'u1')
            """
        ),
        {"id": item_id, "business": business_id, "lineage": lineage_id, "text": text_value},
    )
    return item_id


def _insert_business(connection) -> str:
    business_id = str(uuid.uuid4())
    connection.execute(
        text("INSERT INTO business (id, name) VALUES (:id, 'Shop')"), {"id": business_id}
    )
    return business_id


def test_upgrade_creates_schema_and_can_be_rerun(engine: Engine) -> None:
    assert main(["upgrade"]) == 0
    assert TABLES <= set(inspect(engine).get_table_names())
    assert _revision(engine) == "0004"
    assert main(["upgrade"]) == 0
    assert main(["current"]) == 0


def test_downgrade_and_upgrade_again(engine: Engine) -> None:
    assert main(["upgrade"]) == 0
    assert main(["downgrade", "0001", "--allow-data-loss"]) == 0
    assert "knowledge_item" not in inspect(engine).get_table_names()
    assert main(["downgrade", "base", "--allow-data-loss"]) == 0
    assert not TABLES & set(inspect(engine).get_table_names())
    assert main(["upgrade"]) == 0


def test_job_waits_for_a_running_job(engine: Engine) -> None:
    # Alembic's context is process-global, so a held lock stands in for the other job.
    with ThreadPoolExecutor(max_workers=1) as pool:
        with engine.connect() as holder:
            holder.execute(text("SELECT pg_advisory_lock(:key)"), {"key": ADVISORY_LOCK_KEY})
            job = pool.submit(main, ["upgrade"])
            with pytest.raises(TimeoutError):
                job.result(timeout=2)
            assert "business" not in inspect(engine).get_table_names()
            holder.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": ADVISORY_LOCK_KEY})
        assert job.result(timeout=30) == 0


def test_job_gives_up_when_lock_is_held(engine: Engine) -> None:
    with engine.connect() as holder:
        holder.execute(text("SELECT pg_advisory_lock(:key)"), {"key": ADVISORY_LOCK_KEY})
        assert main(["--lock-timeout", "1", "upgrade"]) == 1
    assert "business" not in inspect(engine).get_table_names()


def test_only_one_ready_item_per_lineage(engine: Engine) -> None:
    assert main(["upgrade"]) == 0
    lineage_id = str(uuid.uuid4())
    with pytest.raises(IntegrityError, match="uq_knowledge_item_one_ready_per_lineage"):
        with create_session_factory(engine).begin() as session:
            business_id = _insert_business(session)
            _insert_ready_item(session, business_id, lineage_id, "Returns in 7 days")
            _insert_ready_item(session, business_id, lineage_id, "Returns in 9 days")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM business")) == 0


@pytest.mark.parametrize("empty", [None, "  "])
def test_ready_item_requires_text(engine: Engine, empty: str | None) -> None:
    assert main(["upgrade"]) == 0
    with pytest.raises(IntegrityError, match="ck_knowledge_item_ready_is_complete"):
        with engine.begin() as connection:
            _insert_ready_item(connection, _insert_business(connection), str(uuid.uuid4()), empty)


def test_chunk_text_is_searchable(engine: Engine) -> None:
    assert main(["upgrade"]) == 0
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_ready_item(connection, business_id, str(uuid.uuid4()), "Returns in 7 days")
        connection.execute(
            text(
                """
                INSERT INTO knowledge_chunk
                    (id, business_id, item_id, language_tag, chunk_index, chunk_text)
                VALUES (:id, :business, :item, 'en', 0, 'Returns in 7 days')
                """
            ),
            {"id": str(uuid.uuid4()), "business": business_id, "item": item_id},
        )
        found = connection.scalar(
            text(
                "SELECT count(*) FROM knowledge_chunk "
                "WHERE search_vector @@ to_tsquery('english', 'return')"
            )
        )
    assert found == 1


def test_downgrade_requires_confirmation() -> None:
    with pytest.raises(SystemExit) as error:
        main(["downgrade", "base"])
    assert error.value.code == 2


def test_missing_database_url_fails_cleanly(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)  # ignore a developer's .env
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert main(["upgrade"]) == 2


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_uses_psycopg(scheme: str) -> None:
    settings = DatabaseSettings(database_url=f"{scheme}://u:p@host/db")
    assert settings.database_url.get_secret_value() == "postgresql+psycopg://u:p@host/db"


def test_invalid_database_url_does_not_leak_password() -> None:
    with pytest.raises(ValidationError) as error:
        DatabaseSettings(database_url="mysql://u:hunter2@host/db")
    assert "hunter2" not in str(error.value)
