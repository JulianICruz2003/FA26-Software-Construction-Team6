"""Task creation and editing form."""

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QWidget,
)

from desktop.ui.layouts import dialog_buttons, dialog_form
from desktop.task_status import TASK_STATUSES, format_timestamp, task_status


class TaskDialog(QDialog):
    def __init__(self, parent=None, *, members=(), task=None):
        super().__init__(parent)
        self.task = task
        title = "Edit Task" if task else "Add Task"
        layout, form = dialog_form(self, title, "Set task details and an optional due date.")

        self.title_input = QLineEdit()
        self.title_input.setMaxLength(200)
        self.title_input.setAccessibleName("Task name")
        if task:
            self.title_input.setText(task["title"])
        form.addRow("&Task name:", self.title_input)

        self.status = QComboBox()
        self.status.setAccessibleName("Task status")
        for status in TASK_STATUSES:
            self.status.addItem(status, status)
        if task:
            self.status.setCurrentIndex(self.status.findData(task_status(task)))
        form.addRow("St&atus:", self.status)

        due_date_row = QWidget()
        due_date_layout = QHBoxLayout(due_date_row)
        due_date_layout.setContentsMargins(0, 0, 0, 0)
        self.has_due_date = QCheckBox("Set due date")
        self.due_date = QDateEdit()
        self.due_date.setCalendarPopup(True)
        self.due_date.setDisplayFormat("yyyy-MM-dd")
        self.due_date.setAccessibleName("Task due date")
        self.due_date.setDate(QDate.currentDate())
        self.due_date.setEnabled(False)
        self.has_due_date.toggled.connect(self.due_date.setEnabled)
        due_date_layout.addWidget(self.has_due_date)
        due_date_layout.addWidget(self.due_date, 1)
        if task and task.get("due_date"):
            self.has_due_date.setChecked(True)
            self.due_date.setDate(QDate.fromString(task["due_date"], "yyyy-MM-dd"))
        form.addRow("Due date:", due_date_row)

        self.assignee = QComboBox()
        self.assignee.setAccessibleName("Assigned student")
        self.assignee.addItem("Unassigned", None)
        for member in members:
            if member.get("account_role") == "Student":
                self.assignee.addItem(
                    f"{member['name']} ({member['email']})",
                    member["user_id"],
                )
        if task:
            assigned_index = self.assignee.findData(task.get("assignee_id"))
            if assigned_index >= 0:
                self.assignee.setCurrentIndex(assigned_index)
        form.addRow("&Student:", self.assignee)

        if task:
            form.addRow("Assigned:", QLabel(format_timestamp(task.get("assigned_at"))))
            form.addRow("Completed:", QLabel(format_timestamp(task.get("completed_at"))))

        buttons = dialog_buttons()
        layout.addWidget(buttons)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)

    def validate_and_accept(self):
        if not self.title_input.text().strip():
            QMessageBox.warning(self, "Missing Task Name", "Please enter a task name.")
            return
        self.accept()

    def get_data(self):
        return {
            "title": self.title_input.text().strip(),
            "status": self.status.currentData(),
            "due_date": (
                self.due_date.date().toString("yyyy-MM-dd")
                if self.has_due_date.isChecked()
                else None
            ),
            "assignee_id": self.assignee.currentData(),
        }
