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
