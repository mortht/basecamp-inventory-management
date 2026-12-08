"""
Tests for restocking order API endpoints.
"""
import json
import math

import pytest

import mock_data


@pytest.fixture(autouse=True)
def isolated_restocking_orders(tmp_path, monkeypatch):
    """Redirect order persistence to a temp file and start from an empty list.

    Without this, POST tests would rewrite the tracked server/data file and
    leak orders between tests.
    """
    orders_file = tmp_path / "restocking_orders.json"
    orders_file.write_text("[]")
    monkeypatch.setattr(mock_data, "RESTOCKING_ORDERS_FILE", str(orders_file))
    # Clear in place: main.py reads the same list object through mock_data
    saved = list(mock_data.restocking_orders)
    mock_data.restocking_orders.clear()
    yield orders_file
    mock_data.restocking_orders.clear()
    mock_data.restocking_orders.extend(saved)


@pytest.fixture
def forecasts(client):
    """Demand forecasts keyed by SKU."""
    return {f["item_sku"]: f for f in client.get("/api/demand").json()}


class TestRestockingEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_all_restocking_orders(self, client):
        """Test getting restocking orders returns a list."""
        response = client.get("/api/restocking-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_demand_forecast_restocking_fields(self, client):
        """Test that forecasts carry unit cost and lead time."""
        data = client.get("/api/demand").json()
        assert len(data) > 0
        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert forecast["unit_cost"] > 0
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["lead_time_days"] > 0

    def test_create_restocking_order(self, client, forecasts, isolated_restocking_orders):
        """Test creating an order computes totals and the max lead time."""
        skus = ["GSK-203", "MTR-304", "FLT-405"]
        payload = {
            "budget": 100000,
            "items": [{"sku": sku, "quantity": 10} for sku in skus],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert len(order["order_number"].split("-")[-1]) == 4
        assert order["budget"] == 100000
        assert len(order["items"]) == 3

        expected_total = sum(forecasts[s]["unit_cost"] * 10 for s in skus)
        assert abs(order["total_value"] - expected_total) < 0.01
        for item in order["items"]:
            assert abs(item["line_total"] - item["unit_cost"] * item["quantity"]) < 0.01

        # Order lead time is the slowest item's lead time
        assert order["lead_time_days"] == max(forecasts[s]["lead_time_days"] for s in skus)
        assert "T" in order["submitted_date"]
        assert "T" in order["expected_delivery"]
        assert order["expected_delivery"] > order["submitted_date"]

        # Persisted to the (redirected) file and listed by GET
        saved = json.loads(isolated_restocking_orders.read_text())
        assert [o["id"] for o in saved] == [order["id"]]
        listed = client.get("/api/restocking-orders").json()
        assert [o["id"] for o in listed] == [order["id"]]

    def test_restocking_order_numbers_increment(self, client):
        """Test that consecutive orders get sequential order numbers."""
        payload = {"budget": 1000, "items": [{"sku": "GSK-203", "quantity": 1}]}
        first = client.post("/api/restocking-orders", json=payload).json()
        second = client.post("/api/restocking-orders", json=payload).json()
        assert first["order_number"].endswith("-0001")
        assert second["order_number"].endswith("-0002")

    def test_create_restocking_order_at_exact_budget(self, client, forecasts):
        """Test that an order costing exactly the budget is accepted."""
        cost = forecasts["GSK-203"]["unit_cost"] * 3
        payload = {"budget": round(cost, 2), "items": [{"sku": "GSK-203", "quantity": 3}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 201

    def test_create_restocking_order_over_budget(self, client, forecasts, isolated_restocking_orders):
        """Test that an order over budget is rejected and not saved."""
        cost = forecasts["MTR-304"]["unit_cost"] * 2
        payload = {"budget": cost - 1, "items": [{"sku": "MTR-304", "quantity": 2}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert json.loads(isolated_restocking_orders.read_text()) == []

    def test_create_restocking_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        payload = {"budget": 1000, "items": [{"sku": "NOPE-999", "quantity": 1}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "unknown sku" in response.json()["detail"].lower()

    def test_create_restocking_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restocking-orders", json={"budget": 1000, "items": []})
        assert response.status_code == 400

    @pytest.mark.parametrize("quantity", [0, -5])
    def test_create_restocking_order_non_positive_quantity(self, client, quantity):
        """Test that zero and negative quantities are rejected."""
        payload = {"budget": 1000, "items": [{"sku": "GSK-203", "quantity": quantity}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400

    def test_create_restocking_order_duplicate_sku(self, client):
        """Test that the same SKU twice in one order is rejected."""
        payload = {
            "budget": 1000,
            "items": [{"sku": "GSK-203", "quantity": 1}, {"sku": "GSK-203", "quantity": 1}],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400

    def test_create_restocking_order_ignores_client_prices(self, client, forecasts):
        """Test that client-sent prices and lead times are ignored."""
        real_cost = forecasts["MTR-304"]["unit_cost"]
        payload = {
            "budget": 10,
            "items": [{"sku": "MTR-304", "quantity": 1, "unit_cost": 0.01, "lead_time_days": 1}],
        }
        # At the real price this is over the $10 budget
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400

        payload["budget"] = math.ceil(real_cost)
        order = client.post("/api/restocking-orders", json=payload).json()
        assert order["items"][0]["unit_cost"] == real_cost
        assert order["lead_time_days"] == forecasts["MTR-304"]["lead_time_days"]

    def test_get_restocking_orders_newest_first(self, client):
        """Test that orders are listed newest first."""
        mock_data.restocking_orders.extend([
            {"id": "a", "order_number": "RST-2026-0001", "items": [], "total_value": 0,
             "budget": 0, "status": "Submitted", "submitted_date": "2026-01-01T00:00:00",
             "lead_time_days": 1, "expected_delivery": "2026-01-02T00:00:00"},
            {"id": "b", "order_number": "RST-2026-0002", "items": [], "total_value": 0,
             "budget": 0, "status": "Submitted", "submitted_date": "2026-02-01T00:00:00",
             "lead_time_days": 1, "expected_delivery": "2026-02-02T00:00:00"},
        ])
        listed = client.get("/api/restocking-orders").json()
        assert [o["id"] for o in listed] == ["b", "a"]

    def test_concurrent_restocking_orders_get_unique_numbers(self, client, isolated_restocking_orders):
        """Test that simultaneous POSTs neither share a number nor drop an order."""
        from concurrent.futures import ThreadPoolExecutor

        payload = {"budget": 1000, "items": [{"sku": "GSK-203", "quantity": 1}]}
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(
                lambda _: client.post("/api/restocking-orders", json=payload), range(16)
            ))
        assert all(r.status_code == 201 for r in responses)
        numbers = {r.json()["order_number"] for r in responses}
        assert len(numbers) == 16
        assert len(json.loads(isolated_restocking_orders.read_text())) == 16
