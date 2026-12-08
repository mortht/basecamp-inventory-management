"""
Tests for task API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_tasks():
    """Empty the in-memory task list around each test.

    Cleared in place (not rebound) so every reference to main.tasks stays valid.
    """
    main.tasks.clear()
    yield
    main.tasks.clear()


def _create(client, **overrides):
    payload = {"title": "Check stock levels", "priority": "high", "dueDate": "2026-12-31"}
    payload.update(overrides)
    return client.post("/api/tasks", json=payload)


class TestTasksEndpoints:
    """Test suite for task-related endpoints."""

    def test_get_all_tasks(self, client):
        """Test getting all tasks returns a list."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task returns it pending with a string id."""
        response = _create(client)
        assert response.status_code == 201

        task = response.json()
        assert isinstance(task["id"], str)
        assert task["title"] == "Check stock levels"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2026-12-31"
        assert task["status"] == "pending"

    def test_create_task_inserted_first(self, client):
        """Test the newest task is first in the list."""
        _create(client, title="First")
        second = _create(client, title="Second").json()

        data = client.get("/api/tasks").json()
        assert len(data) == 2
        assert data[0]["id"] == second["id"]

    def test_toggle_task_both_ways(self, client):
        """Test PATCH toggles pending -> completed -> pending."""
        task_id = _create(client).json()["id"]

        response = client.patch(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        response = client.patch(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert response.json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task removes it from the list."""
        task_id = _create(client).json()["id"]

        response = client.delete(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert client.get("/api/tasks").json() == []

    def test_toggle_nonexistent_task(self, client):
        """Test toggling an unknown task returns 404."""
        response = client.patch("/api/tasks/nonexistent-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_nonexistent_task(self, client):
        """Test deleting an unknown task returns 404."""
        response = client.delete("/api/tasks/nonexistent-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_create_task_empty_title(self, client):
        """Test a blank title is rejected with 400."""
        response = _create(client, title="   ")
        assert response.status_code == 400
        assert client.get("/api/tasks").json() == []

    def test_create_task_invalid_priority(self, client):
        """Test an unknown priority is rejected with 422."""
        response = _create(client, priority="urgent")
        assert response.status_code == 422

    def test_create_task_invalid_due_date(self, client):
        """Test a malformed or missing dueDate is rejected with 422."""
        assert _create(client, dueDate="not-a-date").status_code == 422
        response = client.post("/api/tasks", json={"title": "No date", "priority": "low"})
        assert response.status_code == 422
