"""RAG-WS-T01: only members of a business can use its knowledge APIs (REQ-NFR-001)."""

import pytest
from fastapi.testclient import TestClient

ITEM = {"title": "Secret price list", "language_tag": "en", "text": "Serum costs 1499"}


def _as(user_id: str) -> dict[str, str]:
    return {"X-User-Id": user_id}


def _create_business(client: TestClient, owner: str) -> str:
    response = client.post("/workspace/businesses", json={"name": "Shop"}, headers=_as(owner))
    assert response.status_code == 200
    assert response.json()["assistant_state"] == "off"
    return response.json()["id"]


def _create_item(client: TestClient, business_id: str, user_id: str) -> str:
    response = client.post(
        f"/knowledge/businesses/{business_id}/items/text", json=ITEM, headers=_as(user_id)
    )
    assert response.status_code == 200
    return response.json()["id"]


@pytest.mark.parametrize("role", ["owner", "sales", "member"])
def test_every_member_role_can_manage_knowledge(client: TestClient, role: str):
    business_id = _create_business(client, "owner")
    if role != "owner":
        added = client.post(
            f"/workspace/businesses/{business_id}/members",
            json={"user_id": role, "role": role},
            headers=_as("owner"),
        )
        assert added.status_code == 200

    item_id = _create_item(client, business_id, role)
    listed = client.get(f"/knowledge/businesses/{business_id}/items", headers=_as(role))
    assert [item["id"] for item in listed.json()] == [item_id]
    for action, status in (("mark-ready", "ready"), ("withdraw", "withdrawn")):
        response = client.post(f"/knowledge/items/{item_id}/{action}", headers=_as(role))
        assert response.status_code == 200
        assert response.json()["status"] == status


@pytest.mark.parametrize("outsider", ["stranger", "other-owner"])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [("POST", "items/text", ITEM), ("GET", "items", None)],
)
def test_outsider_is_refused_like_unknown_business(
    client: TestClient, outsider: str, method: str, path: str, body: dict | None
):
    business_id = _create_business(client, "owner")
    _create_business(client, "other-owner")
    _create_item(client, business_id, "owner")

    refused, unknown = (
        client.request(
            method, f"/knowledge/businesses/{bid}/{path}", json=body, headers=_as(outsider)
        )
        for bid in (business_id, "no-such-business")
    )
    assert refused.status_code == unknown.status_code == 404
    assert refused.json() == unknown.json() == {"detail": "business not found"}

    items = client.get(f"/knowledge/businesses/{business_id}/items", headers=_as("owner"))
    assert len(items.json()) == 1


@pytest.mark.parametrize("outsider", ["stranger", "other-owner"])
@pytest.mark.parametrize("action", ["mark-ready", "withdraw"])
def test_outsider_is_refused_like_unknown_item(client: TestClient, outsider: str, action: str):
    business_id = _create_business(client, "owner")
    _create_business(client, "other-owner")
    item_id = _create_item(client, business_id, "owner")

    refused, unknown = (
        client.post(f"/knowledge/items/{iid}/{action}", headers=_as(outsider))
        for iid in (item_id, "no-such-item")
    )
    assert refused.status_code == unknown.status_code == 404
    assert refused.json() == unknown.json()

    items = client.get(f"/knowledge/businesses/{business_id}/items", headers=_as("owner"))
    assert items.json()[0]["status"] == "draft"
