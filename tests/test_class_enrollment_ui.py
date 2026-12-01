from threading import Event
from time import monotonic
from unittest.mock import Mock

import httpx
import pytest
from PySide6.QtTest import QTest

from desktop.dialogs.join_class_dialog import JoinClassDialog
from desktop.pages.professor_classes import MyClassesPage
from desktop.pages.student_classes import StudentClassesPage


CODE = "827eba44-349b-48e3-bb57-f31ad30a4540"
COURSE = {"id": 7, "course_name": "Field Methods", "crn": "12345", "semester": "Fall 2026"}


def wait_for_ui(condition):
    deadline = monotonic() + 2
    while not condition() and monotonic() < deadline:
        QTest.qWait(10)
    assert condition()


@pytest.mark.parametrize(("status", "message"), [
    (404, "No class found"),
    (409, "already enrolled"),
    (401, "session has expired"),
])
def test_join_dialog_keeps_open_and_reports_errors(qt_widget, status, message):
    api = Mock()
    request = httpx.Request("POST", "http://localhost/classes/join")
    api.join_class.side_effect = httpx.HTTPStatusError(
        "Join failed", request=request, response=httpx.Response(status, request=request)
    )
    dialog = qt_widget(JoinClassDialog, api)

    dialog.enrollment_code.setText("12345")
    dialog.join_class()
    api.join_class.assert_not_called()
    assert "Enter a valid enrollment code" in dialog.feedback.text()

    dialog.enrollment_code.setText(f" {CODE.upper()} ")
    dialog.join_class()
    api.join_class.assert_called_once_with(CODE)
    assert message in dialog.feedback.text()
    assert dialog.joined_course is None


def test_student_confirms_leave_and_class_list_refreshes(qt_widget, monkeypatch):
    api = Mock()
    api.get_classes.side_effect = [[COURSE], []]
    api.get_projects.return_value = []
    confirm = Mock(side_effect=[False, True])
    monkeypatch.setattr("desktop.pages.student_classes.confirm_removal", confirm)
    page = qt_widget(StudentClassesPage, api)
    page.load_classes()
    assert not page.leave_button.isEnabled()

    page.table.selectRow(0)
    page.leave_button.click()
    api.leave_class.assert_not_called()
    assert page.table.rowCount() == 1

    page.leave_button.click()
    assert confirm.call_args.args[1] == "Leave Field Methods?"
    api.leave_class.assert_called_once_with(COURSE["id"])
    assert page.table.rowCount() == 0
    assert not page.leave_button.isEnabled()
    assert page.enrollment_status.text() == "You left Field Methods."


def test_professor_roster_refreshes_while_selected_and_visible(qt_widget):
    api = Mock()
    api.get_classes.return_value = [{**COURSE, "enrollment_code": CODE}]
    api.get_class_roster.return_value = []
    page = qt_widget(MyClassesPage, api)
    page.show()
    page.load_classes()
    assert not page.roster_timer.isActive()
    page.roster_timer.setInterval(20)
    page.table.selectRow(0)
    assert page.enrollment_code.text() == CODE
    assert page.enrollment_code.isReadOnly()
    assert page.roster_table.rowCount() == 0
    assert page.roster_timer.isActive()

    api.get_class_roster.return_value = [{"name": "Enrolled Student", "email": "student@example.com"}]
    wait_for_ui(lambda: page.roster_table.rowCount() == 1)
    assert page.roster_table.item(0, 0).text() == "Enrolled Student"

    api.get_class_roster.return_value = []
    wait_for_ui(lambda: page.roster_table.rowCount() == 0)
    api.get_class_roster.assert_called_with(COURSE["id"])

    page.hide()
    assert not page.roster_timer.isActive()


def test_slow_roster_request_does_not_block_or_populate_another_class(qt_widget):
    second_course = {**COURSE, "id": 8, "course_name": "Lab Methods"}
    first_started = Event()
    release_first = Event()
    api = Mock()
    api.get_classes.return_value = [COURSE, second_course]

    def get_roster(class_id):
        if class_id == COURSE["id"]:
            first_started.set()
            release_first.wait(3)
            return [{"name": "First Student", "email": "first@example.com"}]
        return [{"name": "Second Student", "email": "second@example.com"}]

    api.get_class_roster.side_effect = get_roster
    page = qt_widget(MyClassesPage, api)
    page.show()
    page.load_classes()
    try:
        page.table.selectRow(0)
        wait_for_ui(first_started.is_set)
        assert page.roster_status.text() == "Loading student roster…"
        page.table.selectRow(1)
        api.get_class_roster.assert_called_once_with(COURSE["id"])
    finally:
        release_first.set()

    wait_for_ui(lambda: page.roster_table.rowCount() == 1)
    assert page.roster_table.item(0, 0).text() == "Second Student"
    api.get_class_roster.assert_called_with(second_course["id"])
