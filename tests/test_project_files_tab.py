from threading import Event
from unittest.mock import Mock

import httpx
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication, QFileDialog

from desktop.pages.workspace import files


def drain_worker():
    for _ in range(3):
        assert QThreadPool.globalInstance().waitForDone(2000)
        QApplication.processEvents()


def record(project_id, file_id, filename, uploader, *, can_delete=True):
    return {
        "id": file_id, "project_id": project_id, "original_filename": filename,
        "content_type": "text/plain", "size_bytes": 2048, "uploaded_by_name": uploader,
        "uploaded_at": "2026-11-30T18:20:00Z", "can_delete": can_delete,
    }


def test_file_tab_upload_refresh_download_and_remove(qt_widget, monkeypatch, tmp_path):
    api = Mock()
    records = [record(1, 1, "Field notes.txt", "Riley North", can_delete=False)]
    api.get_project_files.side_effect = lambda project: list(records)
    tab = qt_widget(files.FilesTab, api)
    assert not tab.upload_button.isEnabled()
    tab.set_project({"id": 1, "name": "Field Survey"})
    drain_worker()
    table = tab.file_table
    assert table.item(0, 0).text() == "Field notes.txt"
    assert table.item(0, 2).text() == "2.0 KiB"
    assert table.item(0, 3).text() == "Riley North"
    assert table.item(0, 4).text() == files.format_timestamp("2026-11-30T18:20:00Z")
    table.selectRow(0)
    assert not tab.remove_button.isEnabled()
    assert tab.download_button.isEnabled()
    destination = str(tmp_path / "saved.txt")

    def choose_destination(parent, title, suggested, file_filter, **options):
        assert suggested == "Field notes.txt"
        return destination, ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose_destination)
    tab.download_button.click()
    drain_worker()
    api.download_project_file.assert_called_once_with(1, 1, destination)
    assert tab.feedback.text() == "File downloaded."

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *args: (["new.txt", "missing.txt"], ""))

    def upload(project, path):
        if path == "missing.txt":
            raise FileNotFoundError(path)
        records.append(record(project, 2, path, "Sam North"))

    api.upload_project_file.side_effect = upload
    tab.upload_button.click()
    drain_worker()
    assert [call.args for call in api.upload_project_file.call_args_list] == [
        (1, "new.txt"), (1, "missing.txt"),
    ]
    assert table.rowCount() == 2
    assert table.item(1, 3).text() == "Sam North"
    assert "Uploaded 1 of 2" in tab.feedback.text()
    assert "missing.txt" in tab.feedback.text()
    assert tab.feedback.property("uiTone") == "error"

    table.selectRow(1)
    monkeypatch.setattr(files, "confirm_removal", lambda *args, **kwargs: False)
    tab.remove_button.click()
    api.delete_project_file.assert_not_called()
    monkeypatch.setattr(files, "confirm_removal", lambda *args, **kwargs: True)
    api.delete_project_file.side_effect = lambda project, file_id: records.pop()
    tab.remove_button.click()
    drain_worker()
    api.delete_project_file.assert_called_once_with(1, 2)
    assert table.rowCount() == 1
    assert "Shared file removed." in tab.feedback.text()


def test_project_switch_ignores_late_result_and_refresh_recovers(qt_widget):
    api = Mock()
    unblock = Event()

    def get_files(project):
        if project == 1:
            assert unblock.wait(2)
            return [record(1, 1, "Old.txt", "Riley North")]
        if project == 2:
            raise httpx.ConnectError("offline")
        return [record(3, 8, "New.txt", "Sam North")]

    api.get_project_files.side_effect = get_files
    tab = qt_widget(files.FilesTab, api)
    tab.set_project({"id": 1, "name": "Old Project"})
    tab.set_project({"id": 2, "name": "Current Project"})
    assert tab.file_table.rowCount() == 0
    assert not tab.download_button.isEnabled()
    unblock.set()
    drain_worker()
    assert tab.file_table.rowCount() == 0
    assert "Select Refresh to retry" in tab.feedback.text()
    api.get_project_files.side_effect = None
    api.get_project_files.return_value = [record(2, 7, "Shared.txt", "Sam North")]
    tab.refresh_button.click()
    drain_worker()
    assert tab.file_table.item(0, 0).text() == "Shared.txt"
    assert tab.file_table.item(0, 3).text() == "Sam North"
    assert "Stored on the server" in tab.file_count.text()
    tab.set_project({"id": 3, "name": "Another Project"})
    assert tab.file_table.rowCount() == 0
    api.get_project_files.return_value = [record(3, 8, "New.txt", "Sam North")]
    drain_worker()
    # A follow-up refresh should reflect that project's latest server data.
    tab.refresh()
    drain_worker()
    assert tab.file_table.item(0, 0).text() == "New.txt"


def test_clearing_project_discards_pending_file_list(qt_widget):
    api = Mock()
    api.get_project_files.return_value = [record(1, 1, "Old.txt", "Riley North")]
    tab = qt_widget(files.FilesTab, api)
    tab.set_project({"id": 1, "name": "Old Project"})
    tab.clear_project()
    drain_worker()
    assert tab.file_table.rowCount() == 0
    assert tab.project_label.text() == "No project selected"
    assert not tab.download_button.isEnabled()
    assert not tab.refresh_button.isEnabled()


def test_file_table_remains_usable_at_minimum_window_size(qt_widget):
    from PySide6.QtWidgets import QScrollArea

    from desktop.app_window import MainWindow
    from desktop.ui import tokens

    api = Mock()
    api.get_classes.return_value = []
    api.get_projects.return_value = []
    api.get_tasks.return_value = []
    api.get_team_members.return_value = []
    api.get_project_files.return_value = [record(1, 1, "Notes.txt", "Sam North")]
    window = qt_widget(MainWindow, api, {"id": 4, "account_role": "Student"})
    window.resize(*tokens.WINDOW_MINIMUM)
    window.show_project_workspace({"id": 1, "name": "Field Survey"})
    workspace = window.project_workspace
    tab = workspace.files_tab
    workspace.tabs.setCurrentWidget(tab)
    window.show()
    drain_worker()
    assert window.size().toTuple() == tokens.WINDOW_MINIMUM
    assert tab.file_table.viewport().height() > 0
    assert tab.findChild(QScrollArea).verticalScrollBar().maximum() > 0
    assert tab.file_table.item(0, 0).text() == "Notes.txt"
