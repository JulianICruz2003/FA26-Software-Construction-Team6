from datetime import date
from unittest.mock import Mock

import httpx
import pytest

from desktop.task_progress import deadline_entries, load_task_entries, summarize


TODAY = date(2026, 11, 30)


def task(task_id, project_id=1, *, status="To Do", assignee=7, due=None):
    return {
        "id": task_id, "project_id": project_id, "title": f"Task {task_id}",
        "status": status, "assignee_id": assignee, "due_date": due,
    }


def test_deadline_boundaries_and_stable_order():
    api = Mock()
    api.get_tasks.return_value = [
        task(3, due="2026-11-30"), task(7, due="2026-12-07"),
        task(2, due="2026-11-30"), task(9, due="2026-12-06"),
        task(5, due="2026-11-29"), task(6, due="2026-11-28"),
        task(4, due="2026-12-01", status="Completed"), task(8),
        task(10, due="2026-11-28", status="Completed"),
    ]
    entries = load_task_entries(api, [{"id": 1, "name": "Survey"}], today=TODAY)
    upcoming, overdue = deadline_entries(entries)
    assert [entry.task["id"] for entry in upcoming] == [2, 3, 9]
    assert [entry.task["id"] for entry in overdue] == [6, 5]
    assert {entry.task["id"]: entry.deadline for entry in entries} == {
        3: "Due Today", 7: "Later", 2: "Due Today", 9: "Upcoming", 5: "Overdue",
        6: "Overdue", 4: "Completed", 8: "No Deadline", 10: "Completed",
    }


def test_weighted_progress_scope_duplicates_and_legacy_status():
    api = Mock()
    one = {"id": 1, "name": "Survey"}
    two = {"id": 2, "name": "Mapping"}
    legacy = task(1)
    del legacy["status"]
    legacy["is_complete"] = True
    api.get_tasks.side_effect = lambda project_id: {
        1: [legacy, legacy],
        2: [task(2, 2, assignee=8), task(3, 2, assignee=None),
            task(4, 2, status="In Progress"), task(5, 2, status="Completed")],
    }[project_id]
    all_entries = load_task_entries(api, [one, one, two], today=TODAY)
    assert [call.args for call in api.get_tasks.call_args_list] == [(1,), (2,)]
    progress = summarize(all_entries)
    assert (progress.total, progress.completed, progress.in_progress, progress.to_do, progress.percentage) == (
        5, 2, 1, 2, 40,
    )
    personal = load_task_entries(api, [one, two], personal=True, student_id=7, today=TODAY)
    assert [entry.task["id"] for entry in personal] == [1, 4, 5]
    assert summarize(personal).percentage == 67
    assert summarize(personal[:1]).percentage == 100
    assert summarize([]).percentage == 0


def test_failed_or_malformed_project_tasks_do_not_return_partial_totals():
    api = Mock()
    projects = [{"id": 1, "name": "Survey"}, {"id": 2, "name": "Mapping"}]
    api.get_tasks.side_effect = [[task(1)], httpx.ConnectError("offline")]
    with pytest.raises(httpx.ConnectError):
        load_task_entries(api, projects, today=TODAY)
    api.get_tasks.side_effect = [[task(1)], [task(2, 2, due="invalid")]]
    with pytest.raises(ValueError):
        load_task_entries(api, projects, today=TODAY)
    api.get_tasks.reset_mock()
    with pytest.raises(ValueError, match="student ID"):
        load_task_entries(api, projects, personal=True, today=TODAY)
    api.get_tasks.assert_not_called()
