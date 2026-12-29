"""Task 13: admin knowledge read APIs (parse-report, catalogue-items, list items)."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from sqlalchemy import Engine

from tests.admin.test_knowledge_upload import (
    _CSV_HEADER,
    _ROW,
    _admin_client,
    _ingest_app,
    _seed_member,
    engine,
)


def _upload_catalogue(
    client, business_id: uuid.UUID, *, user_id: str = "user-1"
) -> tuple[uuid.UUID, uuid.UUID]:
    csv_bytes = (_CSV_HEADER + _ROW).encode("utf-8")
    response = client.post(
        f"/knowledge/businesses/{business_id}/upload",
        headers={"X-User-Id": user_id},
        files={"file": ("products.csv", csv_bytes, "text/csv")},
        data={"language_tag": "en"},
    )
    assert response.status_code == 202
    body = response.json()
    return uuid.UUID(body["knowledge_item_id"]), uuid.UUID(body["job_id"])


def test_non_member_list_business_items_returns_404(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine, user_id="member-only")
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    response = client.get(
        f"/knowledge/businesses/{business_id}/items",
        headers={"X-User-Id": "stranger"},
    )
    assert response.status_code == 404


def test_non_member_parse_report_returns_404(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine, user_id="member-only")
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    item_id, _ = _upload_catalogue(client, business_id, user_id="member-only")
    response = client.get(
        f"/knowledge/items/{item_id}/parse-report",
        headers={"X-User-Id": "stranger"},
    )
    assert response.status_code == 404


def test_member_upload_and_four_read_endpoints_return_expected_status_codes(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    item_id, _ = _upload_catalogue(client, business_id)

    parse_response = client.get(
        f"/knowledge/items/{item_id}/parse-report",
        headers={"X-User-Id": "user-1"},
    )
    assert parse_response.status_code == 200
    report = parse_response.json()
    assert report["rows_ok"] == 1

    catalogue_response = client.get(
        f"/knowledge/items/{item_id}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    )
    assert catalogue_response.status_code == 200
    page = catalogue_response.json()
    assert page["total"] == 1
    assert page["items"][0]["external_item_id"] == "ABH-001"

    list_response = client.get(
        f"/knowledge/businesses/{business_id}/items",
        headers={"X-User-Id": "user-1"},
    )
    assert list_response.status_code == 200
    items_page = list_response.json()
    assert items_page["total"] == 1
    assert items_page["items"][0]["id"] == str(item_id)


def test_member_list_business_catalogue_items_returns_only_that_business_rows(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET …/businesses/{business_id}/catalogue-items is scoped to the path business."""
    business_a = _seed_member(engine)
    business_b = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    item_a, _ = _upload_catalogue(client, business_a)
    item_b, _ = _upload_catalogue(client, business_b)

    response_a = client.get(
        f"/knowledge/businesses/{business_a}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    )
    assert response_a.status_code == 200
    page_a = response_a.json()
    assert page_a["total"] == 1
    assert page_a["items"][0]["knowledge_item_id"] == str(item_a)
    assert page_a["items"][0]["external_item_id"] == "ABH-001"

    response_b = client.get(
        f"/knowledge/businesses/{business_b}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    )
    assert response_b.status_code == 200
    page_b = response_b.json()
    assert page_b["total"] == 1
    assert page_b["items"][0]["knowledge_item_id"] == str(item_b)
    assert item_a != item_b


def test_member_list_business_catalogue_items_returns_uploaded_rows(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    item_id, _ = _upload_catalogue(client, business_id)
    response = client.get(
        f"/knowledge/businesses/{business_id}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    )
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 1
    assert page["items"][0]["external_item_id"] == "ABH-001"
    assert page["items"][0]["knowledge_item_id"] == str(item_id)


def test_member_list_business_catalogue_items_filters_by_knowledge_item_id(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    item_id, _ = _upload_catalogue(client, business_id)
    other_item = uuid.uuid4()
    response = client.get(
        f"/knowledge/businesses/{business_id}/catalogue-items",
        headers={"X-User-Id": "user-1"},
        params={"knowledge_item_id": str(other_item)},
    )
    assert response.status_code == 200
    assert response.json()["total"] == 0

    filtered = client.get(
        f"/knowledge/businesses/{business_id}/catalogue-items",
        headers={"X-User-Id": "user-1"},
        params={"knowledge_item_id": str(item_id)},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1


def test_non_member_list_business_catalogue_items_returns_404(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine, user_id="member-only")
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    response = client.get(
        f"/knowledge/businesses/{business_id}/catalogue-items",
        headers={"X-User-Id": "stranger"},
    )
    assert response.status_code == 404


def test_unknown_knowledge_item_parse_report_returns_404(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    missing = uuid.uuid4()
    response = client.get(
        f"/knowledge/items/{missing}/parse-report",
        headers={"X-User-Id": "user-1"},
    )
    assert response.status_code == 404


def test_delete_catalogue_item_removes_row_from_business_list(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    _upload_catalogue(client, business_id)
    list_before = client.get(
        f"/knowledge/businesses/{business_id}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    )
    assert list_before.status_code == 200
    assert list_before.json()["total"] == 1
    catalogue_item_id = list_before.json()["items"][0]["id"]

    delete_response = client.delete(
        f"/knowledge/businesses/{business_id}/catalogue-items/{catalogue_item_id}",
        headers={"X-User-Id": "user-1"},
    )
    assert delete_response.status_code == 204

    list_after = client.get(
        f"/knowledge/businesses/{business_id}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    )
    assert list_after.status_code == 200
    assert list_after.json()["total"] == 0


def test_delete_catalogue_item_does_not_affect_other_business(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_a = _seed_member(engine)
    business_b = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    _upload_catalogue(client, business_a)
    _upload_catalogue(client, business_b)
    item_a = client.get(
        f"/knowledge/businesses/{business_a}/catalogue-items",
        headers={"X-User-Id": "user-1"},
    ).json()["items"][0]["id"]

    response = client.delete(
        f"/knowledge/businesses/{business_a}/catalogue-items/{item_a}",
        headers={"X-User-Id": "user-1"},
    )
    assert response.status_code == 204

    assert (
        client.get(
            f"/knowledge/businesses/{business_a}/catalogue-items",
            headers={"X-User-Id": "user-1"},
        ).json()["total"]
        == 0
    )
    assert (
        client.get(
            f"/knowledge/businesses/{business_b}/catalogue-items",
            headers={"X-User-Id": "user-1"},
        ).json()["total"]
        == 1
    )


def test_delete_nonexistent_catalogue_item_returns_404(
    engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    business_id = _seed_member(engine)
    client = _admin_client(
        engine,
        ingest_app=_ingest_app(engine),
        upload_root=tmp_path / "uploads",
        monkeypatch=monkeypatch,
    )
    missing = uuid.uuid4()
    response = client.delete(
        f"/knowledge/businesses/{business_id}/catalogue-items/{missing}",
        headers={"X-User-Id": "user-1"},
    )
    assert response.status_code == 404