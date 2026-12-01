from datetime import date
from functools import partial
from unittest.mock import Mock

import httpx
import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from desktop.app_window import MainWindow
from desktop.pages import task_progress
from desktop.ui import tokens


@pytest.fixture
def progress_data(monkeypatch):
    monkeypatch.setattr(
        task_progress, "load_task_entries",
        partial(task_progress.load_task_entries, today=date(2026, 11, 30)),
    )
    courses = [
        {"id": 1, "course_name": "Mapping", "crn": "01234", "semester": "Fall 2026"},
        {"id": 2, "course_name": "Field Work", "crn": "01235", "semester": "Fall 2026"},
    ]
    projects = [
        {"id": 10, "name": "River", "class_id": 1, "course": courses[0], "team_name": "River Team"},
        {"id": 11, "name": "Forest", "class_id": 2, "course": courses[1], "deadline": "2026-12-15"},
        {"id": 12, "name": "Private project"},
        {"id": 13, "name": "Shared across courses", "class_id": 3},
    ]

    def task(task_id, project_id, title, status, assignee_id, due_date=None):
        return dict(
            id=task_id, project_id=project_id, title=title, status=status,
            assignee_id=assignee_id, due_date=due_date,
        )

    tasks = {
        10: [
            task(1, 10, "River Overdue", "To Do", 7, "2026-11-29"),
            task(2, 10, "River Finished", "Completed", 7, "2026-12-01"),
            task(3, 10, "Teammate Work", "To Do", 8),
            task(4, 10, "No Owner", "To Do", None, "2026-12-02"),
        ],
        11: [task(5, 11, "Tree Survey", "In Progress", 7, "2026-11-30")],
        12: [],
        13: [],
    }
    api = Mock()
    api.get_classes.return_value = courses
    api.get_projects.return_value = projects
    api.get_tasks.side_effect = lambda project_id: tasks[project_id]
    api.get_team_members.return_value = []
    return api, projects, tasks


def labels(widget):
    QApplication.processEvents()
    return [label.text() for label in widget.findChildren(QLabel) if not label.isHidden()]


def select(control, value):
    index = control.findData(value)
    assert index >= 0
    control.setCurrentIndex(index)


def click_named(widget, name):
    next(control for control in widget.findChildren(QPushButton)
         if not control.isHidden() and control.accessibleName() == name).click()


def test_student_progress_filters_navigation_and_refresh(qt_widget, progress_data):
    api, projects, tasks = progress_data
    window = qt_widget(MainWindow, api, {"id": 7, "name": "Alex North", "account_role": "Student"})
    window.resize(*tokens.WINDOW_MINIMUM)
    window.show()
    dashboard = window.pages.currentWidget()
    assert "Total enrolled classes: 2" in labels(dashboard.classes_overview)
    assert "Total personal projects: 4" in labels(dashboard.projects_overview)
    assert "1 of 3 assigned tasks complete (33%)" in labels(dashboard.task_overview)
    assert "To Do: 1 · In Progress: 1 · Completed: 1" in labels(dashboard.task_overview)
    assert "Upcoming task deadlines: 1" in labels(dashboard.task_overview)
    assert "Overdue tasks: 1" in labels(dashboard.task_overview)
    assert "Tree Survey" in labels(dashboard.task_overview)
    assert "River Overdue" in labels(dashboard.task_overview)
    api.get_projects.assert_called_once_with()
    assert [call.args for call in api.get_tasks.call_args_list] == [(10,), (11,), (12,), (13,)]

    click_named(dashboard.task_overview, "Open tasks for River Overdue in River")
    assert window.current_project == projects[0]
    assert window.project_workspace.tabs.currentWidget() is window.project_workspace.tasks_tab

    window.navigate("My Tasks")
    page = window.pages.currentWidget()
    assert "River Finished" in labels(page.results)
    assert "Teammate Work" not in labels(page.results)
    assert "No Owner" not in labels(page.results)
    select(page.project_filter, 11)
    select(page.status_filter, "In Progress")
    select(page.deadline_filter, "Upcoming")
    page.search.setText("FOREST")
    assert "Tree Survey" in labels(page.results)
    assert "River Finished" not in labels(page.results)
    page.search.setText("absent")
    assert "No tasks match your filters." in labels(page.results)
    page.search.clear()
    click_named(page.results, "Open tasks for Tree Survey in Forest")
    assert window.current_project == projects[1]
    assert window.project_workspace.tabs.currentWidget() is window.project_workspace.tasks_tab

    tasks[11][0]["status"] = "Completed"
    window.navigate("My Tasks")
    assert "2 of 3 assigned tasks complete (67%)" in labels(page.summary)
    assert "No tasks match your filters." in labels(page.results)
    select(page.status_filter, None)
    select(page.deadline_filter, None)
    assert "Tree Survey" in labels(page.results)
    api.get_tasks.reset_mock()
    click_named(page.results, "Open tasks for Tree Survey in Forest")
    api.get_tasks.assert_called_once_with(11)


def test_professor_scope_and_project_filters(qt_widget, progress_data):
    api, projects, tasks = progress_data
    window = qt_widget(MainWindow, api, {"id": 25, "name": "Robin North", "account_role": "Professor"})
    dashboard = window.pages.currentWidget()
    assert "Total classes taught: 2" in labels(dashboard.classes_overview)
    assert "Total class projects: 2" in labels(dashboard.projects_overview)
    assert "1 of 5 tasks complete (20%)" in labels(dashboard.task_overview)
    assert "Upcoming task deadlines: 2" in labels(dashboard.task_overview)
    assert "Overdue tasks: 1" in labels(dashboard.task_overview)
    assert "No Owner" in labels(dashboard.task_overview)
    assert any("Unassigned" in text for text in labels(dashboard.task_overview))
    assert [call.args for call in api.get_tasks.call_args_list] == [(10,), (11,)]

    window.navigate("Reviews / Progress")
    page = window.pages.currentWidget()
    assert page.project_filter.count() == 3
    select(page.class_filter, 1)
    select(page.project_filter, 10)
    assert "1 of 4 tasks complete (25%)" in labels(page.summary)
    assert "River Overdue" in labels(page.results)
    select(page.class_filter, 2)
    assert page.project_filter.currentData() is None
    assert page.project_filter.findData(10) == -1
    assert "Project deadline: 2026-12-15" in labels(page.results)
    click_named(page.results, "Open project Forest")
    assert window.current_project == projects[1]

    tasks[11].clear()
    window.navigate("Reviews / Progress")
    assert "No tasks yet." in labels(page.results)
    assert "Overdue tasks: 0" in labels(page.summary)


@pytest.mark.parametrize(("role", "page_name"), [
    ("Student", "My Tasks"), ("Professor", "Reviews / Progress"),
])
def test_empty_and_failure_states_clear_stale_totals(qt_widget, progress_data, role, page_name):
    api, _, tasks = progress_data
    window = qt_widget(MainWindow, api, {"id": 7, "account_role": role})
    window.navigate(page_name)
    page = window.pages.currentWidget()
    error_request = httpx.Request("GET", "https://api.example.com")
    error = httpx.HTTPStatusError("Expired", request=error_request, response=httpx.Response(401))

    def fail_after_first(project_id):
        if project_id == 10:
            return tasks[10]
        raise error

    api.get_tasks.side_effect = fail_after_first
    page.refresh()
    assert not page.ready
    assert page.summary.isHidden()
    assert page.results.isHidden()
    assert page.project_filter.count() == 1
    assert page.feedback.text() == "Session expired. Sign in again."
    window.navigate("Dashboard")
    dashboard = window.pages.currentWidget()
    assert "Session expired. Sign in again." in labels(dashboard.task_overview)
    assert not any("complete (" in text for text in labels(dashboard.task_overview))

    api.get_projects.return_value = []
    window.navigate(page_name)
    assert page.ready
    assert labels(page.results)[1] == (
        "You have no assigned tasks yet." if role == "Student" else "No associated projects in this scope."
    )


def test_sign_out_and_new_window_use_only_new_account_assignments(qt_widget, progress_data):
    api, _, _ = progress_data
    first = qt_widget(MainWindow, api, {"id": 7, "account_role": "Student"})
    first.navigate("My Tasks")
    assert "River Finished" in labels(first.pages.currentWidget().results)
    first.sign_out()
    api.logout.assert_called_once_with()

    second = qt_widget(MainWindow, api, {"id": 8, "account_role": "Student"})
    second.navigate("My Tasks")
    page = second.pages.currentWidget()
    assert "Teammate Work" in labels(page.results)
    assert "River Finished" not in labels(page.results)
    assert "0 of 1 assigned tasks complete (0%)" in labels(page.summary)
