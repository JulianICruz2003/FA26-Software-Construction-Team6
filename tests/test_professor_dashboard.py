from time import monotonic
from unittest.mock import Mock

import httpx
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QPushButton

from desktop.app_window import MainWindow
from desktop.dialogs.create_project import CreateProjectDialog
from desktop.ui import tokens


def professor_window(qt_widget):
    api = Mock()
    courses = [
        {"id": 1, "course_name": "Field Methods", "crn": "12345", "semester": "Fall 2026"},
        {"id": 2, "course_name": "Mapping", "crn": "12346", "semester": "Fall 2026"},
        {"id": 3, "course_name": "Field Lab", "crn": "12347", "semester": "Fall 2026"},
    ]

    def project(project_id, name, course):
        return {
            "id": project_id, "name": name, "description": "Survey and analysis",
            "team_name": "Trail Team", "deadline": "2026-12-08",
            "class_id": course["id"] if course else None, "course": course,
        }

    other = dict(courses[0], id=4, course_name="Other Course")
    projects = [
        project(10, "River Survey", courses[0]),
        project(11, "Town Map", courses[1]),
        project(12, "Shared Notes", other),
        project(13, "Standalone Notes", None),
    ]
    api.get_classes.return_value = courses
    api.get_projects.return_value = projects
    api.get_class_roster.return_value = [{"name": "Sam Rivers", "email": "sam@example.com"}]
    api.get_tasks.return_value = []
    api.get_team_members.return_value = []
    window = qt_widget(MainWindow, api, {"name": "Alex Morgan", "account_role": "Professor"})
    window.resize(*tokens.WINDOW_MINIMUM)
    window.show()
    return window, api, courses, projects


def test_professor_dashboard_counts_metadata_and_workspace(qt_widget):
    window, api, courses, projects = professor_window(qt_widget)
    dashboard = window.pages.currentWidget()
    class_labels = [label.text() for label in dashboard.classes_overview.findChildren(QLabel)]
    project_labels = [label.text() for label in dashboard.projects_overview.findChildren(QLabel)]
    assert "Total classes taught: 3" in class_labels
    assert "Field Methods · CRN 12345 · Fall 2026 · 1 project" in class_labels
    assert "Field Lab · CRN 12347 · Fall 2026 · 0 projects" in class_labels
    assert "Total class projects: 2" in project_labels
    assert "Field Methods · Trail Team" in project_labels
    assert [control.text() for control in dashboard.projects_overview.findChildren(QPushButton)] == [
        "Open River Survey", "Open Town Map",
    ]
    dashboard.projects_overview.findChildren(QPushButton)[0].click()
    assert window.pages.currentWidget() is window.page_by_name["Project Workspace"]
    assert window.current_project == projects[0]
    tabs = window.project_workspace.tabs
    assert [tabs.tabText(index) for index in range(tabs.count())] == ["Overview", "Tasks", "Files", "Team"]

    projects.append(dict(projects[0], id=14, name="New Survey"))
    window.navigate("Dashboard")
    assert "Total class projects: 3" in [
        label.text() for label in dashboard.projects_overview.findChildren(QLabel)
    ]


def test_professor_class_selection_roster_search_and_workspace(qt_widget):
    window, api, courses, projects = professor_window(qt_widget)
    window.navigate("My Classes")
    classes = window.pages.currentWidget()
    assert classes.table.rowCount() == 3
    assert classes.table.item(0, 3).text() == "1"
    assert classes.table.item(2, 3).text() == "0"
    assert not classes.view_projects.isEnabled()

    classes.table.selectRow(2)
    classes.view_projects.click()
    browser = window.pages.currentWidget()
    assert browser.class_filter.currentData() == courses[2]["id"]
    assert browser.load_status.text() == "This class has no associated projects yet."

    window.navigate("My Classes")
    classes.table.selectRow(0)
    deadline = monotonic() + 2
    while classes.roster_table.rowCount() == 0 and monotonic() < deadline:
        QTest.qWait(10)
    assert classes.roster_table.rowCount() == 1
    api.get_class_roster.assert_called_with(courses[0]["id"])
    assert classes.roster_table.item(0, 0).text() == "Sam Rivers"
    assert classes.roster_table.item(0, 1).text() == "sam@example.com"
    classes.view_projects.click()
    assert browser.class_filter.currentData() == courses[0]["id"]
    assert browser.class_filter.count() == 4
    assert browser.project_list.count() == 2

    def visible_projects():
        return [
            browser.project_list.item(row).text() for row in range(browser.project_list.count())
            if not browser.project_list.item(row).isHidden()
        ]

    assert visible_projects() == ["River Survey"]
    browser.class_filter.setCurrentIndex(0)
    assert visible_projects() == ["River Survey", "Town Map"]
    browser.search.setText("mApPiNg")
    assert visible_projects() == ["Town Map"]
    item = browser.project_list.item(1)
    assert "Trail Team" in item.data(Qt.ItemDataRole.AccessibleDescriptionRole)
    assert "Due 2026-12-08" in item.data(Qt.ItemDataRole.AccessibleDescriptionRole)
    browser.project_list.setCurrentItem(item)
    QTest.keyClick(browser.project_list, Qt.Key.Key_Return)
    assert window.pages.currentWidget() is window.page_by_name["Project Workspace"]
    assert window.current_project == projects[1]


def test_professor_empty_error_retry_and_class_creation_refresh(qt_widget):
    window, api, courses, projects = professor_window(qt_widget)
    api.get_classes.return_value = []
    window.navigate("Dashboard")
    dashboard = window.pages.currentWidget()
    assert dashboard.classes_overview.body.itemAt(1).widget().text() == "Total classes taught: 0"
    assert dashboard.classes_overview.body.itemAt(2).widget().text() == "You are not teaching any classes yet."
    assert dashboard.projects_overview.body.itemAt(1).widget().text() == "Total class projects: 0"
    window.navigate("My Classes")
    assert window.pages.currentWidget().table.rowCount() == 0

    def create_class(course_name, crn, semester):
        course = {"id": 5, "course_name": course_name, "crn": crn, "semester": semester}
        api.get_classes.return_value.append(course)
        return course

    api.create_class.side_effect = create_class
    dashboard.quick_actions["Create Class"].click()
    create_page = window.pages.currentWidget()
    create_page.course_name.setText("New Class")
    create_page.crn.setText("12349")
    create_page.create_class()
    window.navigate("Dashboard")
    assert dashboard.classes_overview.body.itemAt(1).widget().text() == "Total classes taught: 1"
    assert "New Class" in dashboard.classes_overview.body.itemAt(2).widget().text()

    api.get_projects.side_effect = httpx.ConnectError("offline")
    window.navigate("Dashboard")
    assert dashboard.classes_overview.body.itemAt(1).widget().text() == "Total classes taught: 1"
    assert "retry" in dashboard.projects_overview.body.itemAt(1).widget().text()
    window.navigate("My Classes")
    classes = window.pages.currentWidget()
    classes.table.selectRow(0)
    classes.view_projects.click()
    browser = window.pages.currentWidget()
    assert "retry" in browser.load_status.text()
    api.get_projects.side_effect = None
    browser.refresh_button.click()
    assert browser.class_filter.currentData() == 5
    assert browser.load_status.text() == "This class has no associated projects yet."


def test_professor_can_create_class_project_from_browser(qt_widget, monkeypatch):
    window, api, courses, projects = professor_window(qt_widget)
    window.navigate("Class Projects")
    browser = window.pages.currentWidget()
    course = courses[2]

    def fill_dialog(dialog):
        choices = [dialog.class_selector.itemData(i) for i in range(dialog.class_selector.count())]
        assert choices == [None, *(course["id"] for course in courses)]
        dialog.class_selector.setCurrentIndex(dialog.class_selector.findData(course["id"]))
        dialog.project_name.setText("Lab Survey")
        dialog.validate_and_accept()
        return dialog.result()

    def save_project(**fields):
        assert fields["class_id"] == course["id"]
        projects.append(dict(fields, id=15, course=course))

    monkeypatch.setattr(CreateProjectDialog, "exec", fill_dialog)
    api.create_project.side_effect = save_project
    browser.class_filter.setCurrentIndex(browser.class_filter.findData(course["id"]))
    browser.create_button.click()
    api.create_project.assert_called_once()
    assert browser.class_filter.currentData() == course["id"]
    assert [
        browser.project_list.item(row).text() for row in range(browser.project_list.count())
        if not browser.project_list.item(row).isHidden()
    ] == ["Lab Survey"]
