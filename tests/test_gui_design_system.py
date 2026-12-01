from unittest.mock import Mock

import httpx
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from desktop.pages.projects import ProjectsPage
from desktop.pages.project_workspace import ProjectWorkspacePage
from desktop.dialogs.task_dialog import TaskDialog
from desktop.ui.components import FeedbackLabel
from desktop.ui.theme import apply_theme


def test_theme_resolves_resources_and_feedback_updates(qt_app, qt_widget, monkeypatch, tmp_path):
    old_style, old_font, old_palette = qt_app.styleSheet(), qt_app.font(), qt_app.palette()
    monkeypatch.chdir(tmp_path)
    try:
        apply_theme(qt_app)
        assert "$navy" not in qt_app.styleSheet()
        label = qt_widget(FeedbackLabel, "Loading")
        label.set_feedback("Try again", "error")
        assert label.property("uiTone") == "error"
        assert label.text() == "Try again"
    finally:
        qt_app.setStyleSheet(old_style)
        qt_app.setFont(old_font)
        qt_app.setPalette(old_palette)


def test_search_feedback_and_keyboard_activation(qt_widget):
    api = Mock()
    project = {"id": 5, "name": "Robotics Lab"}
    api.get_projects.return_value = [project]
    page = qt_widget(ProjectsPage, api)
    opened = []
    page.project_opened.connect(opened.append)
    page.show()
    page.search.setText("biology")
    assert page.load_status.text() == "No projects match your search."
    page.search.clear()
    page.project_list.setCurrentRow(0)
    page.project_list.setFocus()
    QTest.keyClick(page.project_list, Qt.Key.Key_Return)
    assert opened == [project]


def test_project_task_progress_uses_current_project_only(qt_widget):
    api = Mock()
    api.get_tasks.side_effect = [[{"id": 1, "title": "First", "is_complete": True}], httpx.ConnectError("offline"), []]
    api.get_team_members.return_value = []
    workspace = qt_widget(ProjectWorkspacePage, api)
    workspace.display_project({"id": 1, "name": "First"})
    assert workspace.overview.task_status.text() == "1 of 1 tasks complete (100%)"
    assert workspace.overview.progress.property("uiProgress") == "complete"
    workspace.display_project({"id": 2, "name": "Second"})
    assert workspace.overview.progress.isHidden()
    assert workspace.overview.progress.property("uiProgress") == "incomplete"
    assert "unavailable" in workspace.overview.task_status.text()
    workspace.tasks_tab.retry_button.click()
    assert workspace.overview.task_status.text() == "No tasks yet."


def test_task_filters_combine_student_and_status_and_keep_project_progress(qt_widget):
    api = Mock()
    api.get_team_members.return_value = [
        {
            "id": 70, "user_id": 7, "name": "Alex Student",
            "email": "alex@utep.edu", "account_role": "Student",
            "project_role": "Member",
        },
        {
            "id": 80, "user_id": 8, "name": "Sam Student",
            "email": "sam@utep.edu", "account_role": "Student",
            "project_role": "Member",
        },
    ]
    api.get_tasks.return_value = [
        {
            "id": 1, "title": "Completed by Alex", "status": "Completed",
            "is_complete": True,
            "assignee_id": 7, "assignee_name": "Alex Student",
            "due_date": "2027-01-31",
        },
        {
            "id": 2, "title": "Pending for Alex", "status": "To Do",
            "is_complete": False,
            "assignee_id": 7, "assignee_name": "Alex Student",
            "due_date": None,
        },
        {
            "id": 3, "title": "Pending for Sam", "status": "In Progress",
            "is_complete": False,
            "assignee_id": 8, "assignee_name": "Sam Student",
            "due_date": None,
        },
    ]
    workspace = qt_widget(ProjectWorkspacePage, api)
    workspace.display_project({"id": 10, "name": "Survey"})
    tasks = workspace.tasks_tab

    assert tasks.task_table.item(0, 2).text() == "2027-01-31"
    assert workspace.overview.task_status.text() == "1 of 3 tasks complete (33%)"
    assert workspace.overview.progress.property("uiProgress") == "incomplete"

    tasks.student_filter.setCurrentIndex(tasks.student_filter.findData(7))
    tasks.status_filter.setCurrentIndex(tasks.status_filter.findData("To Do"))
    assert [tasks.task_table.isRowHidden(row) for row in range(3)] == [
        True, False, True
    ]

    tasks.student_filter.setCurrentIndex(tasks.student_filter.findData(None))
    tasks.status_filter.setCurrentIndex(tasks.status_filter.findData("In Progress"))
    assert [tasks.task_table.isRowHidden(row) for row in range(3)] == [
        True, True, False
    ]
    assert workspace.overview.task_status.text() == "1 of 3 tasks complete (33%)"


def test_task_dialog_edits_and_clears_due_date_and_student(qt_widget):
    task = {
        "title": "Review report",
        "status": "In Progress",
        "due_date": "2027-01-31",
        "assignee_id": 7,
        "assigned_at": "2026-11-30T18:00:00+00:00",
        "completed_at": None,
    }
    dialog = qt_widget(
        TaskDialog,
        members=[{
            "user_id": 7,
            "name": "Alex Student",
            "email": "alex@utep.edu",
            "account_role": "Student",
        }],
        task=task,
    )
    assert dialog.has_due_date.isChecked()
    assert dialog.due_date.date().toString("yyyy-MM-dd") == "2027-01-31"
    assert dialog.assignee.currentData() == 7
    assert dialog.status.currentData() == "In Progress"

    dialog.status.setCurrentIndex(dialog.status.findData("Completed"))
    dialog.due_date.setDate(dialog.due_date.date().addDays(1))
    dialog.has_due_date.setChecked(False)
    dialog.assignee.setCurrentIndex(0)
    assert dialog.get_data() == {
        "title": "Review report",
        "status": "Completed",
        "due_date": None,
        "assignee_id": None,
    }


def test_removal_dialog_defaults_to_cancel(qt_app, qt_widget):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialogButtonBox, QWidget

    from desktop.ui.layouts import confirm_removal

    parent = qt_widget(QWidget)
    defaults = []

    def press_default():
        dialog = qt_app.activeModalWidget()
        buttons = dialog.findChild(QDialogButtonBox)
        defaults.append(buttons.button(QDialogButtonBox.StandardButton.Cancel).isDefault())
        QTest.keyClick(dialog, Qt.Key.Key_Return)
        if dialog.isVisible():
            dialog.reject()

    QTimer.singleShot(0, press_default)
    assert not confirm_removal(parent, "Remove this demonstration item?")
    assert defaults == [True]
