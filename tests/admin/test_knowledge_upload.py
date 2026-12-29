"""Task 11: admin POST upload stages CSV, triggers ingest via small internal HTTP call."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text

from pkg.config import AdminSettings, DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.http import INGEST_INTERNAL_TOKEN_HEADER
from pkg.models.knowledge import IngestJobStatus
from services.admin import deps
from services.admin.app import create_app
from services.ingest import deps as ingest_deps
from services.ingest.app import create_app as create_ingest_app
from services.migration.main import main

_CSV_HEADER = (
    "item_id,item_type,name,category,price_or_fee,size_or_duration,"
    "target_audience,description,key_details,source_url\n"
)
_ROW = "ABH-001,Product,Serum,Skincare,799,30ml,All,Desc,Key,https://ex.com\n"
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


def _ingest_app(engine: Engine) -> object:
    ingest_deps._engine = None
    ingest_deps._factory = None
    ingest_deps.get_settings.cache_clear()
    factory = create_session_factory(engine)

    def _override_session() -> Iterator:
        with factory.begin() as session:
            yield session

    app = create_ingest_app()
    app.dependency_overrides[ingest_deps.get_db_session] = _override_session
    return app


def _sync_ingest_transport(ingest_app: object) -> httpx.BaseTransport:
    ingest_client = TestClient(ingest_app)  # type: ignore[arg-type]

    def handler(request: httpx.Request) -> httpx.Response:
        downstream = ingest_client.request(
            request.method,
            request.url.path,
            headers=dict(request.headers),
            content=request.content,
        )
        return httpx.Response(
            downstream.status_code,
            headers=dict(downstream.headers),
            content=downstream.content,
        )

    return httpx.MockTransport(handler)


def _admin_client(
    engine: Engine,
    *,
    ingest_app: object,
    upload_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    transport: httpx.BaseTransport | None = None,
) -> TestClient:
    deps._engine = None
    deps._factory = None
    deps.get_settings.cache_clear()
    factory = create_session_factory(engine)
    monkeypatch.setenv("UPLOAD_ROOT", str(upload_root))
    monkeypatch.setenv("INGEST_BASE_URL", "http://ingest.test")

    if transport is None:
        transport = _sync_ingest_transport(ingest_app)

    ingest_http = httpx.Client(transport=transport, base_url="http://ingest.test")

    def _override_session() -> Iterator:
        with factory.begin() as session:
            yield session

    def _override_ingest_client() -> Iterator[httpx.Client]:
        yield ingest_http

    app = create_app()
    app.dependency_overrides[deps.get_db_session] = _override_session
    app.dependency_overrides[deps.get_ingest_http_client] = _override_ingest_client
    return TestClient(app)


def test_non_member_upload_returns_404(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine, user_id="member-only")
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    csv_bytes = (_CSV_HEADER + _ROW).encode("utf-8")
    response = client.post(
        f"/knowledge/businesses/{business_id}/upload",
        headers={"X-User-Id": "stranger"},
        files={"file": ("products.csv", csv_bytes, "text/csv")},
        data={"language_tag": "en"},
    )
    assert response.status_code == 404


def test_member_upload_returns_202_and_ingest_reaches_succeeded_job(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    upload_root = tmp_path / "uploads"
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=upload_root,
        monkeypatch=monkeypatch,
    )
    csv_bytes = (_CSV_HEADER + _ROW).encode("utf-8")
    response = client.post(
        f"/knowledge/businesses/{business_id}/upload",
        headers={"X-User-Id": "user-1"},
        files={"file": ("products.csv", csv_bytes, "text/csv")},
        data={"language_tag": "en"},
    )
    assert response.status_code == 202
    body = response.json()
    job_id = uuid.UUID(body["job_id"])
    item_id = uuid.UUID(body["knowledge_item_id"])

    with engine.connect() as connection:
        job_status = connection.scalar(
            text("SELECT status FROM ingest_job WHERE id = :id"),
            {"id": job_id},
        )
        extraction = connection.scalar(
            text(
                "SELECT extraction_status FROM knowledge_item "
                "WHERE id = :id AND business_id = :b"
            ),
            {"id": item_id, "b": business_id},
        )
        catalogue_count = connection.scalar(
            text(
                "SELECT count(*) FROM catalogue_item "
                "WHERE knowledge_item_id = :id AND business_id = :b"
            ),
            {"id": item_id, "b": business_id},
        )
    assert job_status == IngestJobStatus.SUCCEEDED.value
    assert extraction == "ok"
    assert catalogue_count == 1


def test_ingest_trigger_request_has_no_csv_body_for_large_upload(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    upload_root = tmp_path / "uploads"
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"status": "succeeded"})

    transport = httpx.MockTransport(handler)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=upload_root,
        monkeypatch=monkeypatch,
        transport=transport,
    )
    large_row = (
        "BIG-001,Product,Name,Cat,1,1,All,"
        + ("x" * 64 * 1024)
        + ",Key,https://ex.com\n"
    )
    csv_bytes = (_CSV_HEADER + large_row).encode("utf-8")
    assert len(csv_bytes) > 50_000

    response = client.post(
        f"/knowledge/businesses/{business_id}/upload",
        headers={"X-User-Id": "user-1"},
        files={"file": ("big.csv", csv_bytes, "text/csv")},
    )
    assert response.status_code == 202
    assert len(captured) == 1
    trigger = captured[0]
    assert trigger.method == "POST"
    assert trigger.content in (b"", None)
    assert len(trigger.content or b"") < 1024


def test_ingest_unreachable_leaves_job_pending(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)

    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=_request)

    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
        transport=httpx.MockTransport(handler),
    )
    response = client.post(
        f"/knowledge/businesses/{business_id}/upload",
        headers={"X-User-Id": "user-1"},
        files={"file": ("products.csv", (_CSV_HEADER + _ROW).encode(), "text/csv")},
    )
    assert response.status_code == 202
    job_id = uuid.UUID(response.json()["job_id"])
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT status, last_error FROM ingest_job WHERE id = :id"),
            {"id": job_id},
        ).one()
    assert row[0] == IngestJobStatus.PENDING.value
    assert row[1] is None


def test_ingest_http_error_marks_job_failed_with_last_error(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="upstream down")

    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
        transport=httpx.MockTransport(handler),
    )
    response = client.post(
        f"/knowledge/businesses/{business_id}/upload",
        headers={"X-User-Id": "user-1"},
        files={"file": ("products.csv", (_CSV_HEADER + _ROW).encode(), "text/csv")},
    )
    assert response.status_code == 202
    job_id = uuid.UUID(response.json()["job_id"])
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT status, last_error FROM ingest_job WHERE id = :id"),
            {"id": job_id},
        ).one()
    assert row[0] == IngestJobStatus.FAILED.value
    assert row[1] is not None
    assert "upstream" in row[1]