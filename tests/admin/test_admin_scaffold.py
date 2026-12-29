"""Task 10: admin and ingest compose scaffold, shared upload volume, and membership 404 on admin routes."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from services.admin import deps
from services.admin.app import create_app
from services.migration.main import main

ROOT = Path(__file__).resolve().parents[2]
_COMPOSE_PATH = ROOT / "docker-compose.yml"


def _wait_for_url(url: str, *, seconds: int) -> None:
    deadline = time.monotonic() + seconds
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001 — poll until health or timeout
            last_error = exc
            time.sleep(1)
    raise AssertionError(f"timed out waiting for {url}: {last_error}")


def _load_compose() -> dict:
    with _COMPOSE_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    server_url = os.environ.get("TEST_DATABASE_URL")
    if not server_url:
        pytest.skip("TEST_DATABASE_URL is not set")
    admin_url = make_url(server_url).set(drivername="postgresql+psycopg")
    name = f"test_{uuid.uuid4().hex}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text(f"CREATE DATABASE {name}"))
    except OperationalError:
        admin.dispose()
        pytest.skip("TEST_DATABASE_URL is not reachable")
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


def test_docker_compose_defines_postgres_migration_admin_and_ingest_services() -> None:
    services = _load_compose()["services"]
    assert set(services) >= {"postgres", "migration", "admin", "ingest"}


def test_compose_admin_and_ingest_mount_same_upload_volume_with_matching_upload_root() -> None:
    compose = _load_compose()
    services = compose["services"]
    admin_uploads = services["admin"]["volumes"]
    ingest_uploads = services["ingest"]["volumes"]
    assert any("./uploads:/uploads" in entry for entry in admin_uploads)
    assert any("./uploads:/uploads" in entry for entry in ingest_uploads)
    assert services["admin"]["environment"]["UPLOAD_ROOT"] == "/uploads"
    assert services["ingest"]["environment"]["UPLOAD_ROOT"] == "/uploads"
    assert "upload-data" not in compose.get("volumes", {})


def _admin_client(engine: Engine) -> TestClient:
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


def test_admin_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_admin_workspace_route_returns_404_for_non_member_x_user_id(
    engine: Engine,
) -> None:
    business_id = _seed_member(engine, user_id="member-only")
    client = _admin_client(engine)
    response = client.get(
        f"/workspace/businesses/{business_id}",
        headers={"X-User-Id": "stranger"},
    )
    assert response.status_code == 404


def test_admin_workspace_route_returns_business_for_member_x_user_id(
    engine: Engine,
) -> None:
    business_id = _seed_member(engine, user_id="member-only")
    client = _admin_client(engine)
    response = client.get(
        f"/workspace/businesses/{business_id}",
        headers={"X-User-Id": "member-only"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(business_id)
    assert body["name"] == "Shop"


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker not on PATH")
def test_docker_compose_up_build_starts_postgres_migration_admin_and_ingest() -> None:
    """Smoke: compose brings up all four services (postgres, migration job, admin, ingest)."""
    subprocess.run(
        ["docker", "compose", "-f", str(_COMPOSE_PATH), "config"],
        check=True,
        cwd=ROOT,
    )
    up = subprocess.run(
        ["docker", "compose", "-f", str(_COMPOSE_PATH), "up", "--build", "-d"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert up.returncode == 0, up.stderr + up.stdout
    ps = subprocess.run(
        ["docker", "compose", "-f", str(_COMPOSE_PATH), "ps", "--format", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "admin" in ps.stdout
    assert "ingest" in ps.stdout
    _wait_for_url("http://127.0.0.1:8000/health", seconds=60)
    _wait_for_url("http://127.0.0.1:8001/health", seconds=60)
    # Leave stack running so Postgres-backed tests in the same pytest run stay green.