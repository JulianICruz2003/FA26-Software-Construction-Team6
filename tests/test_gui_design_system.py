from unittest.mock import Mock

import httpx
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from desktop.pages.projects import ProjectsPage
from desktop.pages.project_workspace import ProjectWorkspacePage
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
    assert workspace.overview.task_status.text() == "1 of 1 tasks complete"
    workspace.display_project({"id": 2, "name": "Second"})
    assert workspace.overview.progress.isHidden()
    assert "unavailable" in workspace.overview.task_status.text()
    workspace.tasks_tab.retry_button.click()
    assert workspace.overview.task_status.text() == "No tasks yet."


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
