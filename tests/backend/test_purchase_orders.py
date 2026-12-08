"""
Tests for purchase order API endpoints.
"""
from datetime import date, timedelta

import pytest

import main


@pytest.fixture(autouse=True)
def reset_purchase_orders():
    """Purchase orders are kept in memory; isolate each test from the others."""
    saved = list(main.purchase_orders)
    main.purchase_orders.clear()
    yield
    main.purchase_orders[:] = saved


def _payload(**overrides):
    data = {
        "backlog_item_id": "1",
        "supplier_name": "FilterMax Inc",
        "quantity": 350,
        "unit_cost": 8.9,
        "expected_delivery_date": (date.today() + timedelta(days=14)).isoformat(),
        "notes": "Urgent",
    }
    data.update(overrides)
    return data


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        """Test creating a purchase order for a backlog item."""
        response = client.post("/api/purchase-orders", json=_payload())
        assert response.status_code == 201

        po = response.json()
        assert po["id"]
        assert po["backlog_item_id"] == "1"
        assert po["supplier_name"] == "FilterMax Inc"
        assert po["quantity"] == 350
        assert abs(po["unit_cost"] - 8.9) < 0.01
        assert po["status"] == "Pending"
        assert po["notes"] == "Urgent"
        assert "T" in po["created_date"]

    def test_get_purchase_order_by_backlog_item(self, client):
        """Test fetching the PO created for a backlog item."""
        created = client.post("/api/purchase-orders", json=_payload()).json()

        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 200
        assert response.json() == created

    def test_get_nonexistent_purchase_order(self, client):
        """Test fetching a PO for a backlog item that has none."""
        response = client.get("/api/purchase-orders/1")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_backlog_reflects_purchase_order(self, client):
        """Test that the backlog flags items that have a PO."""
        client.post("/api/purchase-orders", json=_payload())

        backlog = client.get("/api/backlog").json()
        flags = {item["id"]: item["has_purchase_order"] for item in backlog}
        assert flags["1"] is True
        assert not any(v for k, v in flags.items() if k != "1")

    def test_create_purchase_order_unknown_backlog_item(self, client):
        """Test that an unknown backlog item is rejected."""
        response = client.post("/api/purchase-orders", json=_payload(backlog_item_id="nonexistent-999"))
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_create_duplicate_purchase_order(self, client):
        """Test that a second PO for the same backlog item is rejected."""
        assert client.post("/api/purchase-orders", json=_payload()).status_code == 201

        response = client.post("/api/purchase-orders", json=_payload())
        assert response.status_code == 409
        assert len(main.purchase_orders) == 1

    @pytest.mark.parametrize("overrides", [
        {"supplier_name": "   "},
        {"quantity": 0},
        {"quantity": -5},
        {"unit_cost": -1},
        {"expected_delivery_date": "not-a-date"},
        {"expected_delivery_date": (date.today() - timedelta(days=1)).isoformat()},
    ])
    def test_create_purchase_order_invalid_input(self, client, overrides):
        """Test that invalid fields are rejected with 400 and nothing is stored."""
        response = client.post("/api/purchase-orders", json=_payload(**overrides))
        assert response.status_code == 400
        assert "detail" in response.json()
        assert main.purchase_orders == []

    def test_create_purchase_order_missing_field(self, client):
        """Test that a missing required field fails request validation."""
        data = _payload()
        del data["supplier_name"]
        response = client.post("/api/purchase-orders", json=data)
        assert response.status_code == 422
