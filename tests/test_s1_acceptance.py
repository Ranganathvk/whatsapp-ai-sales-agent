"""S1 acceptance scenarios (maps to Notion S1-T07 and WORKSPACE AC-001–003, AC-008)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from pkg.models.workspace import Role
from services.admin.workspace.errors import WorkspaceError, WorkspaceErrorCode
from services.admin.workspace.service import WorkspaceService


def test_ac_001_create_business_owner_assistant_off(client: TestClient):
    response = client.post(
        "/workspace/businesses",
        json={"name": "Acme"},
        headers={"X-User-Id": "user-owner"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["assistant_state"] == "off"
    assert body["name"] == "Acme"


def test_ac_002_owner_adds_sales_and_member(client: TestClient):
    owner = "user-owner"
    created = client.post(
        "/workspace/businesses",
        json={"name": "Acme"},
        headers={"X-User-Id": owner},
    ).json()
    bid = created["id"]

    assert (
        client.post(
            f"/workspace/businesses/{bid}/members",
            json={"user_id": "sales-1", "role": "sales"},
            headers={"X-User-Id": owner},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/workspace/businesses/{bid}/members",
            json={"user_id": "member-1", "role": "member"},
            headers={"X-User-Id": owner},
        ).status_code
        == 200
    )

    sales_read = client.get(
        f"/workspace/businesses/{bid}", headers={"X-User-Id": "sales-1"}
    )
    assert sales_read.status_code == 200


def test_ac_002_sales_cannot_mutate_membership(client: TestClient):
    owner = "user-owner"
    bid = client.post(
        "/workspace/businesses",
        json={"name": "Acme"},
        headers={"X-User-Id": owner},
    ).json()["id"]
    client.post(
        f"/workspace/businesses/{bid}/members",
        json={"user_id": "sales-1", "role": "sales"},
        headers={"X-User-Id": owner},
    )

    denied = client.post(
        f"/workspace/businesses/{bid}/members",
        json={"user_id": "member-2", "role": "member"},
        headers={"X-User-Id": "sales-1"},
    )
    assert denied.status_code == 403


def test_ac_003_cross_business_isolation(client: TestClient):
    bid_a = client.post(
        "/workspace/businesses",
        json={"name": "A"},
        headers={"X-User-Id": "owner-a"},
    ).json()["id"]
    bid_b = client.post(
        "/workspace/businesses",
        json={"name": "B"},
        headers={"X-User-Id": "owner-b"},
    ).json()["id"]

    response = client.get(
        f"/workspace/businesses/{bid_b}",
        headers={"X-User-Id": "owner-a"},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "business not found"}
    assert "B" not in str(response.json())


def test_ac_008_non_member_get_is_not_found(client: TestClient):
    bid = client.post(
        "/workspace/businesses",
        json={"name": "Acme"},
        headers={"X-User-Id": "owner"},
    ).json()["id"]
    response = client.get(
        f"/workspace/businesses/{bid}",
        headers={"X-User-Id": "support-outsider"},
    )
    assert response.status_code == 404


def test_malformed_business_id_is_not_found(client: TestClient):
    response = client.get(
        "/workspace/businesses/not-a-uuid",
        headers={"X-User-Id": "owner"},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "business not found"}


def test_service_mutation_guard(migrated_engine):
    with Session(migrated_engine) as session:
        svc = WorkspaceService(session)
        view = svc.create_business(actor_user_id="owner", name="X")
        svc.add_member(
            actor_user_id="owner",
            business_id=view.id,
            member_user_id="sales",
            role=Role.SALES,
        )
        session.commit()
        with pytest.raises(WorkspaceError) as exc:
            svc.assert_mutation_allowed(actor_user_id="sales", business_id=view.id)
        assert exc.value.code == WorkspaceErrorCode.FORBIDDEN
