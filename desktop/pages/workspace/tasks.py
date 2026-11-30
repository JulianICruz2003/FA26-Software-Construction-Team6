
import httpx

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox,
)


from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, PageHeader, StatusBadge, button, text_label
from desktop.ui.layouts import vertical_layout


class TasksTab(QWidget):
    progress_changed = Signal(int, int)

    def __init__(self, api_client):
        super().__init__()

        self.api_client = api_client
        self.project_id = None

        layout = vertical_layout(self, margin=tokens.LG, spacing=tokens.MD)

        layout.addWidget(PageHeader("Project Tasks", level="section"))
        self.project_label = text_label("No project selected", "muted")
        layout.addWidget(self.project_label)

        # Task controls
        toolbar = QHBoxLayout()

        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText("Enter a task…")
        self.task_input.setAccessibleName("Task name")

        self.add_button = button("Add Task", "primary")

        toolbar.addWidget(self.task_input)
        toolbar.addWidget(self.add_button)
        layout.addLayout(toolbar)

        # Task table
        self.task_table = QTableWidget()
        self.task_table.setAccessibleName("Project Tasks")
        self.task_table.setAlternatingRowColors(True)
        self.task_table.setShowGrid(False)
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.verticalHeader().setDefaultSectionSize(tokens.ROW)
        self.task_table.setColumnCount(2)
        self.task_table.setHorizontalHeaderLabels([
            "Task Name",
            "Status"
        ])

        self.task_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        self.task_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        self.task_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.task_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        layout.addWidget(self.task_table)

        # Complete task button
        self.complete_button = button("Mark Complete", "secondary")
        layout.addWidget(self.complete_button)

        self.load_status = FeedbackLabel()
        self.load_status.setWordWrap(True)
        self.load_status.hide()
        layout.addWidget(self.load_status)

        self.retry_button = button("Retry Loading Tasks", "secondary")
        self.retry_button.hide()
        layout.addWidget(self.retry_button)

        self.set_task_actions_enabled(False)

        # Connect signals
        self.add_button.clicked.connect(self.add_task)
        self.task_input.returnPressed.connect(self.add_task)
        self.complete_button.clicked.connect(self.mark_complete)
        self.retry_button.clicked.connect(self.load_tasks)

    def set_task_actions_enabled(self, enabled):
        self.task_input.setEnabled(enabled)
        self.add_button.setEnabled(enabled)
        self.complete_button.setEnabled(enabled)

    def load_tasks(self):
        if self.project_id is None:
            return

        self.progress_changed.emit(0, -1)
        self.task_table.setRowCount(0)
        self.set_task_actions_enabled(False)
        self.retry_button.hide()
        self.load_status.hide()

        try:
            tasks = self.api_client.get_tasks(self.project_id)

        except (httpx.HTTPError, ValueError) as error:
            self.load_status.set_feedback(f"Could not load tasks:\n{error}", "error")
            self.load_status.show()
            self.retry_button.show()
            return

        if not tasks:
            self.load_status.set_feedback("No tasks yet. Add a task to get started.", "info")
            self.load_status.show()

        for task in tasks:
            row = self.task_table.rowCount()
            self.task_table.insertRow(row)

            name_item = QTableWidgetItem(task["title"])

            # Save database task ID within the table item
            name_item.setData(
                Qt.ItemDataRole.UserRole,
                task["id"]
            )

            status_text = (
                "Complete" if task["is_complete"] else "Pending"
            )

            self.task_table.setItem(row, 0, name_item)
            self.task_table.setItem(
                row, 1, QTableWidgetItem(status_text)
            )
            status_cell = QWidget()
            status_layout = vertical_layout(status_cell, margin=tokens.XS, spacing=0)
            badge = StatusBadge(status_text, "success" if task["is_complete"] else "warning")
            status_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignVCenter)
            status_cell.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.task_table.setCellWidget(row, 1, status_cell)

        self.set_task_actions_enabled(True)
        self.progress_changed.emit(sum(task["is_complete"] for task in tasks), len(tasks))

    def add_task(self):
        title = self.task_input.text().strip()

        if not title or self.project_id is None:
            return

        try:
            self.api_client.create_task(
                self.project_id,
                title
            )

        except httpx.HTTPError as error:
            QMessageBox.warning(
                self,
                "Save Failed",
                f"Could not save task:\n{error}"
            )
            return

        self.task_input.clear()
        self.load_tasks()

    def mark_complete(self):
        row = self.task_table.currentRow()

        if row < 0 or self.project_id is None:
            return

        item = self.task_table.item(row, 0)

        if item is None:
            return

        task_id = item.data(Qt.ItemDataRole.UserRole)

        try:
            self.api_client.update_task(
                self.project_id,
                task_id,
                True
            )

        except httpx.HTTPError as error:
            QMessageBox.warning(
                self,
                "Update Failed",
                f"Could not update task:\n{error}"
            )
            return

        self.load_tasks()

    def set_project(self, project):
        self.project_id = project["id"]

        self.project_label.setText(
            f"Tasks for: {project['name']}"
        )

        self.task_input.clear()

        # Retrieve tasks belonging to the selected project
        self.load_tasks()
