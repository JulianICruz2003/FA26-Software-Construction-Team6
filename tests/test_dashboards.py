from unittest.mock import Mock

import httpx
import pytest
from PySide6.QtWidgets import QDialog

from desktop.app_window import MainWindow
from desktop.dialogs.login_dialog import LoginDialog
from desktop.pages.professor_dashboard import ProfessorDashboard
from desktop.pages.student_dashboard import StudentDashboard
from desktop.dialogs.join_class_dialog import JoinClassDialog


@pytest.mark.parametrize(
    "role, dashboard_type, navigation, actions",
    [
        (
            "Student",
            StudentDashboard,
            ("Dashboard", "My Classes", "My Projects", "My Tasks", "Project Workspace", "Settings"),
            {
                "View My Classes": "My Classes",
                "Join Class": "My Classes",
                "View My Projects": "My Projects",
                "View My Tasks": "My Tasks",
            },
        ),
        (
            "Professor",
            ProfessorDashboard,
            ("Dashboard", "My Classes", "Class Projects", "Project Workspace", "Reviews / Progress", "Settings"),
            {
                "View My Classes": "My Classes",
                "Create Class": "Create Class",
                "View Class Projects": "Class Projects",
                "Monitor Project Progress": "Reviews / Progress",
            },
        ),
    ],
)
def test_login_dashboard_navigation(qt_widget, role, dashboard_type, navigation, actions, monkeypatch):
    api = Mock()
    api.get_classes.return_value = []
    api.get_projects.return_value = []
    api.get_class_roster.return_value = []
    api.get_current_user.return_value = {"name": "Alex Morgan", "account_role": role}
    join_dialog_exec = Mock(
        return_value=QDialog.DialogCode.Rejected
    )

    monkeypatch.setattr(
        JoinClassDialog,
        "exec",
        join_dialog_exec
    )
    dialog = qt_widget(LoginDialog, api)
    dialog.email_input.setText("alex@example.com")
    dialog.password_input.setText("a long enough password")
    dialog.sign_in_button.click()
    assert dialog.result() == QDialog.DialogCode.Accepted
    api.get_current_user.assert_called_once()

    window = qt_widget(MainWindow, api, dialog.current_user)
    dashboard = window.pages.currentWidget()
    assert isinstance(dashboard, dashboard_type)
    assert tuple(window.navigation_buttons) == navigation

    for destination, button in window.navigation_buttons.items():
        button.click()
        assert button.isChecked()
        assert window.pages.currentWidget() is window.page_by_name[destination]

    for name, destination in actions.items():
        window.navigation_buttons["Dashboard"].click()
        dashboard.quick_actions[name].click()
        assert window.pages.currentWidget() is window.page_by_name[destination]
        page = window.page_by_name[destination]
        if destination == "My Projects":
            assert page.load_status.text() == "You have no personal projects yet."
        elif destination == "Class Projects":
            assert page.load_status.text() == "Your classes have no associated projects yet."
        else:
            assert page.status.text()

    if role == "Student":
        join_dialog_exec.assert_called_once()
    else:
        join_dialog_exec.assert_not_called()
    if role == "Professor":
        api.get_projects.assert_not_called()
    api.get_tasks.assert_not_called()


@pytest.mark.parametrize("user", [None, {}, {"account_role": "Administrator"}])
def test_unsupported_roles_have_no_project_or_class_routes(qt_widget, user):
    api = Mock()
    window = qt_widget(MainWindow, api, user)
    assert tuple(window.page_by_name) == ("Dashboard",)
    assert tuple(window.navigation_buttons) == ("Dashboard",)
    assert window.dashboard_title.text() == "Dashboard unavailable"
    api.get_projects.assert_not_called()

    window.sign_out_button.click()
    api.logout.assert_called_once()
    assert window.sign_out_requested


def test_my_projects_error_retry_and_empty_state(qt_widget):
    api = Mock()
    api.get_classes.return_value = []
    api.get_projects.side_effect = [[], [], httpx.ConnectError("offline"), []]
    window = qt_widget(MainWindow, api, {"name": "Alex Morgan", "account_role": "Student"})

    window.navigation_buttons["My Tasks"].click()
    window.show_project_tasks()
    projects = window.pages.currentWidget()
    assert projects is window.page_by_name["My Projects"]
    assert "Could not load projects" in projects.load_status.text()
    assert not projects.has_loaded

    projects.refresh_button.click()
    assert projects.has_loaded
    assert projects.project_list.count() == 0
    assert projects.load_status.text() == "You have no personal projects yet."


def test_workspace_keeps_selected_project_across_navigation(qt_widget):
    api = Mock()
    project = {"id": 42, "name": "Robotics Lab"}
    api.get_classes.return_value = []
    api.get_projects.return_value = [project]
    api.get_tasks.return_value = []
    api.get_team_members.return_value = []
    window = qt_widget(MainWindow, api, {"id": 7, "name": "Alex Morgan", "account_role": "Student"})

    window.navigate("My Projects")
    projects = window.pages.currentWidget()
    projects.project_list.itemDoubleClicked.emit(projects.project_list.item(0))
    workspace = window.project_workspace
    assert window.pages.currentWidget() is window.page_by_name["Project Workspace"]
    assert workspace.tabs.currentWidget() is workspace.overview

    window.navigation_buttons["Dashboard"].click()
    window.navigation_buttons["My Tasks"].click()
    window.show_project_tasks()
    assert window.current_project == project
    assert workspace.tabs.currentWidget() is workspace.tasks_tab
    window.navigation_buttons["Settings"].click()
    window.navigation_buttons["Project Workspace"].click()
    assert workspace.tabs.currentWidget() is workspace.tasks_tab
    assert workspace.title.text() == "Robotics Lab"
    assert [call.args for call in api.get_tasks.call_args_list] == [(42,)] * 4


def test_student_dashboard_refreshes_counts_after_join_and_create(qt_widget, monkeypatch):
    from desktop.dialogs.create_project import CreateProjectDialog

    course = {"id": 7, "course_name": "Field Methods", "crn": "12345", "semester": "Fall 2026"}
    classes = []
    projects = []
    api = Mock()
    api.get_classes.return_value = classes
    api.get_projects.return_value = projects
    api.get_tasks.return_value = []
    api.get_team_members.return_value = []

    def join_class(crn, semester):
        assert (crn, semester) == (course["crn"], course["semester"])
        classes.append(course)
        return course

    def join_dialog(dialog):
        dialog.crn.setText(course["crn"])
        dialog.semester.setCurrentText("Fall")
        dialog.year.setValue(2026)
        dialog.join_class()
        return dialog.result()

    def save_project(**fields):
        project = {"id": 17, **fields, "course": course}
        projects.append(project)
        return project

    def project_dialog(dialog):
        dialog.project_name.setText("Field report")
        dialog.class_selector.setCurrentIndex(dialog.class_selector.findData(course["id"]))
        return QDialog.DialogCode.Accepted

    api.join_class.side_effect = join_class
    api.create_project.side_effect = save_project
    monkeypatch.setattr(JoinClassDialog, "exec", join_dialog)
    monkeypatch.setattr(CreateProjectDialog, "exec", project_dialog)

    window = qt_widget(MainWindow, api, {"name": "Test Student", "account_role": "Student"})
    dashboard = window.pages.currentWidget()
    assert dashboard.classes_overview.body.itemAt(1).widget().text() == "Total enrolled classes: 0"
    assert "not enrolled" in dashboard.classes_overview.body.itemAt(2).widget().text()
    assert dashboard.projects_overview.body.itemAt(1).widget().text() == "Total personal projects: 0"
    assert "no personal projects" in dashboard.projects_overview.body.itemAt(2).widget().text()

    dashboard.quick_actions["Join Class"].click()
    classes_page = window.pages.currentWidget()
    assert classes_page.table.rowCount() == 1
    assert [classes_page.table.item(0, i).text() for i in range(3)] == [
        "Field Methods", "12345", "Fall 2026",
    ]

    window.navigate("My Projects")
    projects_page = window.pages.currentWidget()
    projects_page.create_button.click()
    assert api.create_project.call_args.kwargs["class_id"] == course["id"]
    assert projects_page.project_list.count() == 1

    window.navigate("My Classes")
    assert classes_page.table.item(0, 3).text() == "Field report"
    window.navigate("Dashboard")
    assert dashboard.classes_overview.body.itemAt(1).widget().text() == "Total enrolled classes: 1"
    assert "Field Methods" in dashboard.classes_overview.body.itemAt(2).widget().text()
    assert dashboard.projects_overview.body.itemAt(1).widget().text() == "Total personal projects: 1"

    dashboard.projects_overview.body.itemAt(2).widget().click()
    assert window.current_project == projects[0]
    assert window.project_workspace.title.text() == "Field report"
    assert [window.project_workspace.tabs.tabText(i) for i in range(4)] == [
        "Overview", "Tasks", "Files", "Team",
    ]


def test_personal_project_search_and_class_filters(qt_widget):
    from desktop.pages.projects import ProjectsPage

    api = Mock()
    course = {"id": 7, "course_name": "Field Methods", "crn": "12345", "semester": "Fall 2026"}
    api.get_projects.return_value = [
        {"id": 1, "name": "Site plan", "class_id": 7, "course": course, "team_name": "Surveyors",
         "deadline": "2026-12-20", "description": "Mapping the site"},
        {"id": 2, "name": "Journal", "class_id": None, "course": None},
    ]
    page = qt_widget(ProjectsPage, api, personal=True)

    def visible_names():
        return [page.project_list.item(row).text() for row in range(page.project_list.count())
                if not page.project_list.item(row).isHidden()]

    card = page.project_list.itemWidget(page.project_list.item(0))
    assert "Field Methods" in card.body.itemAt(1).widget().text()
    assert "Surveyors" in card.body.itemAt(1).widget().text()
    assert "2026-12-20" in card.body.itemAt(1).widget().text()
    assert card.body.itemAt(2).widget().text() == "Mapping the site"
    page.search.setText("SURVEYORS")
    assert visible_names() == ["Site plan"]
    page.class_filter.setCurrentIndex(1)
    assert visible_names() == []
    assert page.load_status.text() == "No projects match your filters."
    page.search.clear()
    assert visible_names() == ["Journal"]
    page.load_projects()
    assert visible_names() == ["Journal"]
    page.class_filter.setCurrentIndex(page.class_filter.findData(course["id"]))
    assert visible_names() == ["Site plan"]


def test_dashboard_load_failures_show_retry_instead_of_counts(qt_widget):
    api = Mock()
    api.get_classes.side_effect = [httpx.ConnectError("offline"), []]
    api.get_projects.side_effect = [httpx.ConnectError("offline"), []]
    window = qt_widget(MainWindow, api, {"account_role": "Student"})
    dashboard = window.pages.currentWidget()
    for card in (dashboard.classes_overview, dashboard.projects_overview):
        status = card.body.itemAt(1).widget()
        assert status.property("uiTone") == "error"
        assert "Refresh Dashboard to retry" in status.text()
    dashboard.refresh()
    assert dashboard.classes_overview.body.itemAt(1).widget().text() == "Total enrolled classes: 0"
    assert dashboard.projects_overview.body.itemAt(1).widget().text() == "Total personal projects: 0"
