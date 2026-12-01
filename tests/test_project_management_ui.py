from unittest.mock import Mock

import httpx

from desktop import app_window
from desktop.dialogs.create_project import CreateProjectDialog


def test_workspace_project_management_refreshes_and_clears(qt_widget, monkeypatch):
    project = {
        "id": 5, "name": "Survey", "description": "Field notes",
        "deadline": "2025-12-01", "team_name": "Field Team", "class_id": 7,
    }
    api = Mock()
    api.get_projects.return_value = [project]
    api.get_classes.return_value = []
    api.get_tasks.return_value = [{"id": 9, "title": "Map site", "status": "To Do"}]
    api.get_project_files.return_value = []
    api.get_team_members.return_value = []
    api.update_project.return_value = {**project, "name": "Updated", "deadline": None}
    window = qt_widget(app_window.MainWindow, api, {"account_role": "Student", "id": 4})
    window.show_project_workspace(project)

    def edit(dialog):
        assert dialog.project_name.text() == "Survey"
        assert dialog.description.toPlainText() == "Field notes"
        assert dialog.deadline.date().toString("yyyy-MM-dd") == "2025-12-01"
        dialog.project_name.setText("Updated")
        dialog.has_deadline.setChecked(False)
        dialog.validate_and_accept()
        return dialog.result()

    monkeypatch.setattr(CreateProjectDialog, "exec", edit)
    window.edit_project_button.click()
    api.update_project.assert_called_once_with(
        5, name="Updated", description="Field notes", deadline=None, team_name="Field Team",
    )
    assert window.project_workspace.title.text() == "Updated"
    assert window.project_workspace.overview.deadline_label.text() == "Not configured"
    assert window.current_project["class_id"] == 7

    monkeypatch.setattr(app_window, "confirm_removal", lambda *args, **kwargs: False)
    window.delete_project_button.click()
    api.delete_project.assert_not_called()
    monkeypatch.setattr(app_window, "confirm_removal", lambda *args, **kwargs: True)
    request = httpx.Request("DELETE", "https://api.example.com/projects/5")
    api.delete_project.side_effect = httpx.HTTPStatusError(
        "Conflict", request=request, response=httpx.Response(409, request=request),
    )
    window.delete_project_button.click()
    assert "Remove shared files" in window.project_feedback.text()
    assert window.current_project["id"] == 5
    api.delete_project.side_effect = None
    api.get_projects.return_value = []
    window.delete_project_button.click()
    assert window.current_project is None
    assert window.pages.currentWidget() is window.page_by_name["My Projects"]
    assert window.project_workspace.tasks_tab.task_table.rowCount() == 0
    assert window.project_workspace.files_tab.project_id is None
    assert window.project_workspace.team_tab.project_id is None
    assert not window.delete_project_button.isEnabled()
