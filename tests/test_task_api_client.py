import json
from types import SimpleNamespace

import httpx
import pytest

from desktop.services import api_client


@pytest.mark.parametrize(("changes", "expected"), [
    (
        {"status": "In Progress", "due_date": "2026-12-08", "assignee_id": 9},
        {"status": "In Progress", "due_date": "2026-12-08", "assignee_id": 9},
    ),
    (
        {"due_date": None, "assignee_id": None},
        {"due_date": None, "assignee_id": None},
    ),
    ({"is_complete": False}, {"is_complete": False}),
])
def test_update_task_sends_patch_payload(monkeypatch, changes, expected):
    def respond(request):
        assert request.method == "PATCH"
        assert request.url.path == "/projects/3/tasks/7"
        assert request.headers["Authorization"] == "Bearer test-session"
        assert json.loads(request.content) == expected
        return httpx.Response(200, json={"id": 7, **expected})

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        api_client, "httpx",
        SimpleNamespace(Client=lambda **kwargs: httpx.Client(transport=transport, **kwargs)),
    )
    monkeypatch.setenv("API_BASE_URL", "http://api.example.com")
    client = api_client.ApiClient()
    client.access_token = "test-session"

    assert client.update_task(3, 7, **changes) == {"id": 7, **expected}
