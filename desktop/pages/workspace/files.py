"""Shared server files for the current project."""

from functools import partial
from pathlib import Path

import httpx
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QGridLayout, QHeaderView, QScrollArea, QTableWidget,
    QTableWidgetItem, QWidget,
)

from desktop.task_status import format_timestamp
from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, PageHeader, button, text_label
from desktop.ui.layouts import confirm_removal, scroll_content, vertical_layout


FILE_ERRORS = (httpx.HTTPError, OSError, ValueError)


def file_error(error):
    if isinstance(error, FileExistsError):
        return "Choose a new filename. The existing local file was kept."
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        messages = {
            401: "Session expired. Sign in again.",
            403: "You do not have permission for this action.",
            404: "The project or file is no longer available.",
            413: "File exceeds the server upload limit.",
            422: "The server rejected the file name or upload.",
            503: "File storage is unavailable or cleanup is pending. Refresh to check the list.",
        }
        return messages.get(code, "The server could not complete the file operation.")
    if isinstance(error, httpx.RequestError):
        return "Unable to connect to the server."
    if isinstance(error, OSError):
        return "Unable to read or save the local file."
    return "The file response was incomplete or invalid."


def file_size(size):
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.1f} MiB"


class FileJobSignals(QObject):
    finished = Signal(object)


class FileJob(QRunnable):
    def __init__(self, generation, action, operation, notice):
        super().__init__()
        self.signals = FileJobSignals()
        self.generation = generation
        self.action = action
        self.operation = operation
        self.notice = notice

    def run(self):
        try:
            result = self.operation()
            error = None
        except FILE_ERRORS as exc:
            result = None
            error = exc
        self.signals.finished.emit((self.generation, self.action, result, error, self.notice))


class FilesTab(QWidget):
    def __init__(self, api_client):
        super().__init__()
        self.api = api_client
        self.project_id = None
        self.generation = 0
        self.busy = False
        area = QScrollArea()
        vertical_layout(self, margin=0, spacing=0).addWidget(area)
        layout = vertical_layout(scroll_content(area), margin=tokens.LG, spacing=tokens.MD)

        layout.addWidget(PageHeader("Project Files", level="section"))
        self.project_label = text_label("No project selected", "muted")
        layout.addWidget(self.project_label)

        toolbar = QGridLayout()
        toolbar.setSpacing(tokens.SM)
        self.upload_button = button("Upload Files", "primary")
        self.download_button = button("Download Selected")
        self.remove_button = button("Remove Selected", "danger")
        self.refresh_button = button("Refresh")
        for index, (control, callback) in enumerate((
            (self.upload_button, self.upload_files), (self.download_button, self.download_file),
            (self.remove_button, self.remove_file), (self.refresh_button, self.refresh),
        )):
            toolbar.addWidget(control, index // 2, index % 2)
            control.clicked.connect(callback)
        layout.addLayout(toolbar)

        self.file_table = QTableWidget(0, 5)
        self.file_table.setAccessibleName("Shared Project Files")
        self.file_table.setMinimumHeight(tokens.ROW * 3)
        self.file_table.setAlternatingRowColors(True)
        self.file_table.setShowGrid(False)
        self.file_table.verticalHeader().setVisible(False)
        self.file_table.verticalHeader().setDefaultSectionSize(tokens.ROW)
        self.file_table.setHorizontalHeaderLabels(["File Name", "Type", "Size", "Uploaded By", "Uploaded At"])
        header = self.file_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.file_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.file_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.file_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.file_table.itemSelectionChanged.connect(self.update_controls)
        layout.addWidget(self.file_table, 1)

        self.file_count = text_label("", "muted")
        layout.addWidget(self.file_count)
        self.feedback = FeedbackLabel()
        layout.addWidget(self.feedback)
        self.update_controls()

    def set_project(self, project):
        self.generation += 1
        self.project_id = project["id"]
        self.project_label.setText(f"Files for: {project['name']}")
        self.load_files()

    @Slot()
    def clear_project(self):
        self.generation += 1
        self.project_id = None
        self.busy = False
        self.project_label.setText("No project selected")
        self.file_table.setRowCount(0)
        self.file_count.clear()
        self.feedback.set_feedback("", "info")
        self.update_controls()

    def refresh(self):
        if self.project_id is not None and not self.busy:
            self.load_files()

    def selected_file(self):
        rows = self.file_table.selectionModel().selectedRows()
        if rows:
            return self.file_table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        return None

    def update_controls(self):
        available = self.project_id is not None and not self.busy
        selected = self.selected_file()
        self.upload_button.setEnabled(available)
        self.refresh_button.setEnabled(available)
        self.download_button.setEnabled(available and selected is not None)
        self.remove_button.setEnabled(available and selected is not None and selected["can_delete"])

    def start_job(self, action, operation, message, notice=None):
        self.busy = True
        self.update_controls()
        self.feedback.set_feedback(message, "info")
        job = FileJob(self.generation, action, operation, notice)
        job.signals.finished.connect(self.finish_job, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(job)

    def load_files(self, notice=None):
        self.file_table.setRowCount(0)
        self.file_count.clear()
        self.start_job("list", partial(self.api.get_project_files, self.project_id),
                       "Loading shared files…", notice)

    @Slot(object)
    def finish_job(self, outcome):
        generation, action, result, error, notice = outcome
        if generation != self.generation:
            return
        self.busy = False
        if action == "list":
            try:
                if error is not None:
                    raise error
                self.show_files(result)
            except FILE_ERRORS as exc:
                message = f"Could not load shared files. {file_error(exc)} Select Refresh to retry."
                if notice:
                    message = f"{notice[0]}\n{message}"
                self.feedback.set_feedback(message, "error")
            else:
                self.feedback.set_feedback(*(notice or ("", "info")))
        elif action in ("delete", "upload"):
            if error is not None:
                notice = (file_error(error), "error")
            elif action == "upload":
                notice = result
            else:
                notice = ("Shared file removed.", "success")
            self.load_files(notice)
            return
        elif error is None:
            self.feedback.set_feedback("File downloaded.", "success")
        else:
            self.feedback.set_feedback(file_error(error), "error")
        self.update_controls()

    def show_files(self, records):
        if not isinstance(records, list):
            raise ValueError("Invalid shared file list")
        rows = []
        for record in records:
            if (
                not isinstance(record, dict) or record.get("project_id") != self.project_id
                or type(record.get("id")) is not int or type(record.get("can_delete")) is not bool
                or type(record.get("size_bytes")) is not int or record["size_bytes"] < 0
                or not all(isinstance(record.get(key), str) for key in (
                    "original_filename", "content_type", "uploaded_by_name", "uploaded_at",
                ))
            ):
                raise ValueError("Invalid shared file metadata")
            rows.append((
                record, record["original_filename"], record["content_type"], file_size(record["size_bytes"]),
                record["uploaded_by_name"], format_timestamp(record["uploaded_at"]),
            ))
        self.file_table.setRowCount(len(rows))
        for row, (record, *values) in enumerate(rows):
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, record)
                self.file_table.setItem(row, column, item)
        self.file_count.setText(
            f"{len(rows)} shared files · Stored on the server" if rows else "No shared files yet."
        )

    def upload_files(self):
        if not self.upload_button.isEnabled():
            return
        paths, _ = QFileDialog.getOpenFileNames(self, "Upload Files", "", "All Files (*)")
        if paths:
            self.start_job("upload", partial(upload_batch, self.api, self.project_id, paths),
                           f"Uploading {len(paths)} file(s)…")

    def download_file(self):
        if not self.download_button.isEnabled():
            return
        record = self.selected_file()
        name = Path(record["original_filename"].replace("\\", "/")).name
        destination, _ = QFileDialog.getSaveFileName(
            self, "Download File", name, "All Files (*)", options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if destination:
            operation = partial(self.api.download_project_file, self.project_id, record["id"], destination)
            self.start_job("download", operation, "Downloading file…")

    def remove_file(self):
        if not self.remove_button.isEnabled():
            return
        record = self.selected_file()
        if confirm_removal(
            self, f"Remove {record['original_filename']} from the server? "
                  "Project members will lose access to this shared copy.",
            title="Remove Shared File",
        ):
            operation = partial(self.api.delete_project_file, self.project_id, record["id"])
            self.start_job("delete", operation, "Removing shared file…")


def upload_batch(api, project_id, paths):
    errors = []
    for path in paths:
        try:
            api.upload_project_file(project_id, path)
        except FILE_ERRORS as error:
            errors.append(f"{Path(path).name}: {file_error(error)}")
    message = f"Uploaded {len(paths) - len(errors)} of {len(paths)} file(s)."
    if errors:
        preview = errors[:3]
        if len(errors) > 3:
            preview.append(f"{len(errors) - 3} additional uploads failed.")
        return "\n".join([message, *preview]), "error"
    return message, "success"
