"""FastAPI smoke tests that don't need the database online."""
from datetime import date

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from server.schemas import TaskCreate, TaskUpdate
from server.main import app


def test_api_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "miner-project-hub-api",
    }


def test_task_schemas_support_optional_due_dates_and_partial_updates() -> None:
    task = TaskCreate(
        title="Prepare map",
        due_date=date(2027, 1, 31),
        assignee_id=7,
    )
    assert task.model_dump() == {
        "title": "Prepare map",
        "status": "To Do",
        "due_date": date(2027, 1, 31),
        "assignee_id": 7,
    }

    update = TaskUpdate(due_date=None, assignee_id=None)
    assert update.model_dump(exclude_unset=True) == {
        "due_date": None,
        "assignee_id": None,
    }

    with pytest.raises(ValidationError):
        TaskUpdate()
    with pytest.raises(ValidationError):
        TaskUpdate(is_complete=None)
    with pytest.raises(ValidationError):
        TaskUpdate(title=None)


def test_task_status_schemas_accept_only_the_workflow_statuses() -> None:
    assert TaskUpdate(status="In Progress").model_dump(exclude_unset=True) == {
        "status": "In Progress"
    }
    assert TaskUpdate(status="Completed", is_complete=True).is_complete is True
    for bad in ({"status": "Done"}, {"status": None}):
        with pytest.raises(ValidationError):
            TaskUpdate(**bad)
    with pytest.raises(ValidationError):
        TaskUpdate(status="To Do", is_complete=True)
    with pytest.raises(ValidationError):
        TaskCreate(title="Prepare map", status="Blocked")
