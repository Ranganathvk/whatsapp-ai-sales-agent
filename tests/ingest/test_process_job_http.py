"""Ingest internal POST /internal/jobs/{job_id}/process (Task 12)."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.http import INGEST_INTERNAL_TOKEN_HEADER
from services.ingest import deps
from services.ingest.app import create_app
from services.ingest.service import stage_catalogue_upload
from services.migration.main import main

_CSV_HEADER = (
    "item_id,item_type,name,category,price_or_fee,size_or_duration,"
    "target_audience,description,key_details,source_url\n"
)
_TOKEN = "test-internal-token"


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
    monkeypatch.setenv("INGEST_INTERNAL_TOKEN", _TOKEN)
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


def _ingest_client(engine: Engine) -> TestClient:
    deps._engine = None
    deps._factory = None
    deps.get_settings.cache_clear()
    factory = create_session_factory(engine)

    def _override_session() -> Iterator:
        with factory.begin() as session:
            yield session

    app = create_app()
    app.dependency_overrides[deps.get_db_session] = _override_session
    return TestClient(app)


def _auth_headers() -> dict[str, str]:
    return {INGEST_INTERNAL_TOKEN_HEADER: _TOKEN}


def test_process_job_returns_401_when_internal_token_missing_or_wrong(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UPLOAD_ROOT", str(tmp_path / "uploads"))
    client = _ingest_client(engine)
    job_id = uuid.uuid4()
    url = f"/internal/jobs/{job_id}/process"

    assert client.post(url).status_code == 401
    assert (
        client.post(url, headers={INGEST_INTERNAL_TOKEN_HEADER: "wrong"}).status_code
        == 401
    )


def test_process_job_returns_404_for_unknown_job_id(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UPLOAD_ROOT", str(tmp_path / "uploads"))
    client = _ingest_client(engine)
    response = client.post(
        f"/internal/jobs/{uuid.uuid4()}/process",
        headers=_auth_headers(),
    )
    assert response.status_code == 404


def test_process_pending_job_returns_200_with_parse_summary(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    upload_root = tmp_path / "uploads"
    monkeypatch.setenv("UPLOAD_ROOT", str(upload_root))
    business_id = _seed_member(engine)
    csv_bytes = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")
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

    client = _ingest_client(engine)
    response = client.post(
        f"/internal/jobs/{staged.job_id}/process",
        headers=_auth_headers(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == str(staged.job_id)
    assert body["knowledge_item_id"] == str(staged.knowledge_item_id)
    assert body["status"] == "succeeded"
    assert body["idempotent"] is False
    assert body["parse_report"]["rows_ok"] == 1


def test_repost_succeeded_job_returns_idempotent_200(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    upload_root = tmp_path / "uploads"
    monkeypatch.setenv("UPLOAD_ROOT", str(upload_root))
    business_id = _seed_member(engine)
    csv_bytes = (
        _CSV_HEADER
        + "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
    ).encode("utf-8")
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

    client = _ingest_client(engine)
    path = f"/internal/jobs/{staged.job_id}/process"
    assert client.post(path, headers=_auth_headers()).status_code == 200
    again = client.post(path, headers=_auth_headers())
    assert again.status_code == 200
    assert again.json()["idempotent"] is True
    assert again.json()["status"] == "succeeded"