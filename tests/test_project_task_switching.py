from unittest.mock import Mock

import httpx
import pytest
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QDialog

from desktop.dialogs.task_dialog import TaskDialog
from desktop.pages.project_workspace import ProjectWorkspacePage


@pytest.mark.parametrize(
    "load_error",
    [httpx.ConnectError("connection lost"), ValueError("invalid response")],
    ids=["connection-failure", "invalid-response"],
)
def test_failed_project_switch_clears_tasks_and_retry_loads_current_project(
    qt_widget, load_error
):
    api_client = Mock()
    api_client.get_team_members.return_value = []
    api_client.get_tasks.side_effect = [
        [{"id": 10, "title": "First project task", "is_complete": False}],
        load_error,
        [{"id": 20, "title": "Second project task", "is_complete": False}],
        [{"id": 20, "title": "Second project task", "status": "In Progress",
          "is_complete": False}],
    ]
    workspace = qt_widget(ProjectWorkspacePage, api_client)
    tasks = workspace.tasks_tab

    workspace.display_project({"id": 1, "name": "First project"})
    assert tasks.task_table.item(0, 0).text() == "First project task"
    tasks.task_table.selectRow(0)

    workspace.display_project({"id": 2, "name": "Second project"})
    assert tasks.project_label.text() == "Tasks for: Second project"
    assert tasks.task_table.rowCount() == 0
    assert not tasks.task_input.isEnabled()
    assert not tasks.add_button.isEnabled()
    assert not tasks.complete_button.isEnabled()
    assert not tasks.load_status.isHidden()
    assert "Could not load tasks" in tasks.load_status.text()
    assert not tasks.retry_button.isHidden()
    tasks.complete_button.click()
    api_client.update_task.assert_not_called()

    tasks.retry_button.click()
    assert [call.args for call in api_client.get_tasks.call_args_list] == [
        (1,), (2,), (2,)
    ]
    assert tasks.task_table.rowCount() == 1
    assert tasks.task_table.item(0, 0).text() == "Second project task"
    assert tasks.retry_button.isHidden()
    assert tasks.load_status.isHidden()
    assert tasks.add_button.isEnabled()
    assert tasks.complete_button.isEnabled()

    tasks.task_table.selectRow(0)
    tasks.complete_button.click()
    api_client.update_task.assert_called_once_with(2, 20, status="In Progress")
    assert tasks.task_table.item(0, 1).text() == "In Progress"


def test_status_button_moves_tasks_through_the_workflow(qt_widget):
    api_client = Mock()
    api_client.get_team_members.return_value = []
    in_progress = {
        "id": 31, "title": "Review report", "status": "In Progress",
        "is_complete": False, "assigned_at": None, "completed_at": None,
    }
    completed = {
        **in_progress, "status": "Completed", "is_complete": True,
        "completed_at": "2026-11-30T20:15:00+00:00",
    }
    api_client.get_tasks.side_effect = [
        [in_progress],
        [completed],
        [{**in_progress, "status": "To Do"}],
    ]
    workspace = qt_widget(ProjectWorkspacePage, api_client)
    workspace.display_project({"id": 3, "name": "Survey"})
    tasks = workspace.tasks_tab

    tasks.task_table.selectRow(0)
    assert tasks.complete_button.text() == "Mark Complete"
    assert tasks.task_table.item(0, 5).text() == "—"
    tasks.complete_button.click()
    api_client.update_task.assert_called_with(3, 31, status="Completed")
    assert tasks.task_table.item(0, 1).text() == "Completed"
    assert tasks.task_table.item(0, 5).text() != "—"
    assert workspace.overview.task_status.text() == "1 of 1 tasks complete (100%)"

    tasks.task_table.selectRow(0)
    assert tasks.complete_button.text() == "Reopen Task"
    tasks.complete_button.click()
    api_client.update_task.assert_called_with(3, 31, status="To Do")
    assert tasks.task_table.item(0, 1).text() == "To Do"

    tasks.task_table.selectRow(0)
    assert tasks.complete_button.text() == "Start Task"


def test_tasks_can_be_added_and_edited_with_due_dates(qt_widget, monkeypatch):
    api_client = Mock()
    api_client.get_team_members.return_value = [{
        "id": 90,
        "user_id": 7,
        "name": "Alex Student",
        "email": "alex@utep.edu",
        "account_role": "Student",
        "project_role": "Member",
    }]
    api_client.get_tasks.return_value = [{
        "id": 20,
        "title": "Review report",
        "is_complete": False,
        "due_date": "2027-01-31",
        "assignee_id": 7,
        "assignee_name": "Alex Student",
    }]
    workspace = qt_widget(ProjectWorkspacePage, api_client)
    workspace.display_project({"id": 2, "name": "Survey"})
    tasks = workspace.tasks_tab

    tasks.task_input.setText("Prepare map")
    tasks.has_due_date.setChecked(True)
    tasks.due_date_input.setDate(QDate.fromString("2027-02-15", "yyyy-MM-dd"))
    tasks.assignee_input.setCurrentIndex(tasks.assignee_input.findData(7))
    tasks.add_button.click()
    api_client.create_task.assert_called_once_with(
        2,
        "Prepare map",
        due_date="2027-02-15",
        assignee_id=7,
    )

    monkeypatch.setattr(
        TaskDialog, "exec", lambda self: QDialog.DialogCode.Accepted
    )
    monkeypatch.setattr(
        TaskDialog,
        "get_data",
        lambda self: {
            "title": "Review report",
            "status": "In Progress",
            "due_date": "2027-03-01",
            "assignee_id": 7,
        },
    )
    tasks.task_table.selectRow(0)
    tasks.edit_button.click()
    api_client.update_task.assert_called_once_with(
        2,
        20,
        title="Review report",
        status="In Progress",
        due_date="2027-03-01",
        assignee_id=7,
    )
