"""Shared Postgres fixtures for admin API tests."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from services.admin.app import create_app
from services.migration.main import main as migrate


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    server_url = os.environ.get("TEST_DATABASE_URL")
    if not server_url:
        pytest.skip("TEST_DATABASE_URL is not set")
    admin_url = make_url(server_url).set(drivername="postgresql+psycopg")
    name = f"admin_{uuid.uuid4().hex}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = admin_url.set(database=name).render_as_string(hide_password=False)
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    try:
        assert migrate(["upgrade"]) == 0
        engine = create_db_engine(DatabaseSettings(), application_name="admin-tests")
        try:
            yield engine
        finally:
            engine.dispose()
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


@pytest.fixture
def client(migrated_engine: Engine) -> Iterator[TestClient]:
    with migrated_engine.begin() as connection:
        connection.execute(
            text(
                """
                TRUNCATE knowledge_chunk, catalogue_item, knowledge_source,
                         knowledge_event, knowledge_item, extra_escalation_rule,
                         stated_hours_window, membership, business
                CASCADE
                """
            )
        )
    app = create_app(session_factory=create_session_factory(migrated_engine))
    with TestClient(app) as test_client:
        yield test_client
