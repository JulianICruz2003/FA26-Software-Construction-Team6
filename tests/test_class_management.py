import json
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel

from desktop.dialogs.edit_class import EditClassDialog
from desktop.pages import professor_classes
from desktop.services import api_client
from desktop.ui import tokens


COURSE = {"id": 4, "course_name": "Mapping", "crn": "01234", "semester": "Fall 2026"}


@pytest.fixture
def classes_page(qt_widget):
    api = Mock()
    api.get_classes.return_value = [dict(COURSE, id=3), COURSE.copy()]
    api.get_projects.return_value = [{"class_id": 4}]
    api.get_class_roster.return_value = [{"name": "Sam Lee", "email": "sam@example.com"}]
    page = qt_widget(professor_classes.MyClassesPage, api)
    page.resize(*tokens.WINDOW_MINIMUM)
    page.show()
    page.load_classes()
    return page, api



def wait_for_roster(page):
    deadline = monotonic() + 2
    while page.roster_table.rowCount() == 0 and monotonic() < deadline:
        QTest.qWait(10)
    assert page.roster_table.rowCount() == 1


def test_management_actions_use_selection_and_preserve_roster_and_project_link(
    classes_page, monkeypatch,
):
    page, api = classes_page
    assert not any(control.isEnabled() for control in page.management_buttons)
    page.table.selectRow(1)
    assert all(control.isEnabled() for control in page.management_buttons)
    assert page.table.item(1, 3).text() == "1"
    wait_for_roster(page)
    assert page.roster_table.item(0, 0).text() == "Sam Lee"
    projects_requested = Mock()
    page.projects_requested.connect(projects_requested)
    page.view_projects.click()
    projects_requested.assert_called_once_with(4)

    def inspect_details(dialog):
        texts = {label.text() for label in dialog.findChildren(QLabel)}
        assert {"Mapping", "01234", "Fall 2026", "Enrolled students", "Associated projects", "1"} <= texts
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(QDialog, "exec", inspect_details)
    page.details_button.click()
    assert api.get_class_roster.call_count == 2
    api.get_class_roster.assert_called_with(4)

    def save(class_id, course_name, crn, semester):
        assert class_id == 4
        api.get_classes.return_value[1].update(
            course_name=course_name, crn=crn, semester=semester,
        )

    def drive_edit(dialog):
        assert dialog.course_name.text() == "Mapping"
        assert dialog.crn.text() == "01234"
        assert dialog.semester.currentText() == "Fall"
        assert dialog.year.value() == 2026
        dialog.course_name.setText("Survey")
        dialog.crn.setText("01235")
        dialog.semester.setCurrentText("Spring")
        dialog.year.setValue(2027)
        dialog.save()
        return dialog.result()

    monkeypatch.setattr(EditClassDialog, "exec", drive_edit)
    api.update_class.side_effect = save
    page.edit_button.click()
    api.update_class.assert_called_once_with(4, "Survey", "01235", "Spring 2027")
    assert page.table.item(1, 0).text() == "Survey"
    assert page.table.item(1, 3).text() == "1"
    assert page.selected_class() is None
    assert page.roster_table.rowCount() == 0


def test_edit_validation_and_non_json_error_keep_dialog_open(qt_widget):
    api = Mock()
    dialog = qt_widget(EditClassDialog, None, api, COURSE)
    dialog.course_name.setText("   ")
    dialog.save()
    assert "course name" in dialog.feedback.text()
    dialog.course_name.setText("Survey")
    dialog.crn.setText("１２３４５")
    dialog.save()
    assert "five digits" in dialog.feedback.text()
    api.update_class.assert_not_called()

    response = httpx.Response(409, text="Conflict", request=httpx.Request("PUT", "https://api.example.com"))
    api.update_class.side_effect = httpx.HTTPStatusError("Conflict", request=response.request, response=response)
    dialog.crn.setText("01235")
    dialog.save()
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert dialog.course_name.text() == "Survey"
    assert "CRN already exists" in dialog.feedback.text()


def test_delete_confirmation_and_refresh(classes_page, monkeypatch):
    page, api = classes_page
    page.table.selectRow(0)
    wait_for_roster(page)

    def inspect_confirmation(dialog):
        box = dialog.findChild(QDialogButtonBox)
        assert box.button(QDialogButtonBox.StandardButton.Cancel).isDefault()
        texts = [label.text() for label in dialog.findChildren(QLabel)]
        assert any("student enrollment records" in text for text in texts)
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(QDialog, "exec", inspect_confirmation)
    page.delete_button.click()
    api.delete_class.assert_not_called()

    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    request = httpx.Request("DELETE", "https://api.example.com/classes/3")
    api.delete_class.side_effect = httpx.HTTPStatusError(
        "Conflict", request=request, response=httpx.Response(409, text="Conflict", request=request),
    )
    page.delete_button.click()
    api.delete_class.assert_called_once_with(3)
    assert "containing projects" in page.management_feedback.text()
    assert page.table.rowCount() == 2
    assert page.roster_table.rowCount() == 1

    api.delete_class.reset_mock(side_effect=True)
    api.get_classes.return_value.pop(0)
    page.delete_button.click()
    api.delete_class.assert_called_once_with(3)
    assert page.table.rowCount() == 1
    assert page.table.item(0, 3).text() == "1"
    assert page.selected_class() is None
    assert page.roster_table.rowCount() == 0
    assert not any(control.isEnabled() for control in page.management_buttons)


def test_class_management_client_sends_authenticated_requests(monkeypatch):
    def respond(request):
        assert request.url.path == "/classes/4"
        assert request.headers["Authorization"] == "Bearer test-session"
        if request.method == "PUT":
            assert json.loads(request.content) == {
                "course_name": "Survey", "crn": "01234", "semester": "Spring 2027",
            }
            return httpx.Response(200, json={"id": 4})
        assert request.method == "DELETE"
        assert request.content == b""
        return httpx.Response(409, text="Conflict")

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        api_client, "httpx",
        SimpleNamespace(Client=lambda **kwargs: httpx.Client(transport=transport, **kwargs)),
    )
    monkeypatch.setenv("API_BASE_URL", "https://api.example.com")
    client = api_client.ApiClient()
    client.access_token = "test-session"
    assert client.update_class(4, "Survey", "01234", "Spring 2027") == {"id": 4}
    with pytest.raises(httpx.HTTPStatusError) as error:
        client.delete_class(4)
    assert error.value.response.status_code == 409
