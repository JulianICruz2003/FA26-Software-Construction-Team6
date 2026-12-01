
import httpx

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QComboBox,
    QDateEdit,
    QCheckBox,
    QLineEdit,
    QDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox,
)


from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, PageHeader, StatusBadge, button, text_label
from desktop.ui.layouts import vertical_layout
from desktop.dialogs.task_dialog import TaskDialog
from desktop.task_status import (
    NEXT_STATUS,
    STATUS_TONES,
    TASK_STATUSES,
    format_timestamp,
    task_status,
)


class TasksTab(QWidget):
    progress_changed = Signal(int, int)

    def __init__(self, api_client):
        super().__init__()

        self.api_client = api_client
        self.project_id = None
        self.tasks = []
        self.members = []

        layout = vertical_layout(self, margin=tokens.LG, spacing=tokens.MD)

        layout.addWidget(PageHeader("Project Tasks", level="section"))
        self.project_label = text_label("No project selected", "muted")
        layout.addWidget(self.project_label)

        # Quick task creation
        toolbar = QHBoxLayout()

        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText("Enter a task")
        self.task_input.setAccessibleName("Task name")
        self.task_input.setMaxLength(200)
        toolbar.addWidget(text_label("Task:", "muted"))
        toolbar.addWidget(self.task_input, 2)

        self.has_due_date = QCheckBox("Due date")
        self.has_due_date.setAccessibleName("Set task due date")
        self.due_date_input = QDateEdit()
        self.due_date_input.setCalendarPopup(True)
        self.due_date_input.setDisplayFormat("yyyy-MM-dd")
        self.due_date_input.setDate(QDate.currentDate())
        self.due_date_input.setEnabled(False)
        self.has_due_date.toggled.connect(self.due_date_input.setEnabled)

        self.assignee_input = QComboBox()
        self.assignee_input.setAccessibleName("Assign task to student")
        self.assignee_input.addItem("Unassigned", None)

        self.add_button = button("Add Task", "primary")

        toolbar.addWidget(self.has_due_date)
        toolbar.addWidget(self.due_date_input, 1)
        toolbar.addWidget(text_label("Student:", "muted"))
        toolbar.addWidget(self.assignee_input, 1)
        toolbar.addWidget(self.add_button)
        layout.addLayout(toolbar)

        filter_toolbar = QHBoxLayout()
        filter_toolbar.addWidget(text_label("Filter by student:", "muted"))
        self.student_filter = QComboBox()
        self.student_filter.setAccessibleName("Filter tasks by student")
        self.student_filter.addItem("All students", None)
        self.student_filter.addItem("Unassigned", -1)
        filter_toolbar.addWidget(self.student_filter, 1)
        filter_toolbar.addWidget(text_label("Filter by status:", "muted"))
        self.status_filter = QComboBox()
        self.status_filter.setAccessibleName("Filter tasks by status")
        self.status_filter.addItem("All statuses", "all")
        for status in TASK_STATUSES:
            self.status_filter.addItem(status, status)
        filter_toolbar.addWidget(self.status_filter, 1)
        layout.addLayout(filter_toolbar)

        # Task table
        self.task_table = QTableWidget()
        self.task_table.setAccessibleName("Project Tasks")
        self.task_table.setAlternatingRowColors(True)
        self.task_table.setShowGrid(False)
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.verticalHeader().setDefaultSectionSize(tokens.ROW)
        self.task_table.setColumnCount(6)
        self.task_table.setHorizontalHeaderLabels([
            "Task Name",
            "Status",
            "Due Date",
            "Student",
            "Assigned",
            "Completed",
        ])

        self.task_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        self.task_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.task_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        for column in range(3, 6):
            self.task_table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )

        self.task_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.task_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        layout.addWidget(self.task_table)

        # Move the selected task to its next status
        self.complete_button = button("Start Task", "secondary")
        self.complete_button.setAccessibleName("Change selected task status")
        layout.addWidget(self.complete_button)
        self.edit_button = button("Edit Selected Task", "secondary")
        layout.addWidget(self.edit_button)

        self.load_status = FeedbackLabel()
        self.load_status.setWordWrap(True)
        self.load_status.hide()
        layout.addWidget(self.load_status)

        self.retry_button = button("Retry Loading Tasks", "secondary")
        self.retry_button.hide()
        layout.addWidget(self.retry_button)

        self.set_task_actions_enabled(False)
        self.student_filter.setEnabled(False)
        self.status_filter.setEnabled(False)

        # Connect signals
        self.add_button.clicked.connect(self.add_task)
        self.task_input.returnPressed.connect(self.add_task)
        self.complete_button.clicked.connect(self.advance_status)
        self.task_table.itemSelectionChanged.connect(
            self.update_completion_button_text
        )
        self.edit_button.clicked.connect(self.edit_task)
        self.student_filter.currentIndexChanged.connect(self.apply_filters)
        self.status_filter.currentIndexChanged.connect(self.apply_filters)
        self.retry_button.clicked.connect(self.load_tasks)

    def set_task_actions_enabled(self, enabled):
        self.task_input.setEnabled(enabled)
        self.has_due_date.setEnabled(enabled)
        self.due_date_input.setEnabled(enabled and self.has_due_date.isChecked())
        self.assignee_input.setEnabled(enabled)
        self.add_button.setEnabled(enabled)
        self.complete_button.setEnabled(enabled)
        self.edit_button.setEnabled(enabled)

    def load_tasks(self):
        if self.project_id is None:
            return

        self.progress_changed.emit(0, -1)
        self.task_table.setRowCount(0)
        self.tasks = []
        self.set_task_actions_enabled(False)
        self.student_filter.setEnabled(False)
        self.status_filter.setEnabled(False)
        self.retry_button.hide()
        self.load_status.hide()

        try:
            members = self.api_client.get_team_members(self.project_id)
            tasks = self.api_client.get_tasks(self.project_id)

        except (httpx.HTTPError, ValueError) as error:
            self.load_status.set_feedback(
                f"Could not load tasks and project students:\n{error}", "error"
            )
            self.load_status.show()
            self.retry_button.show()
            return

        self.members = members
        self.tasks = tasks
        self.populate_student_selectors()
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

            status_text = task_status(task)

            self.task_table.setItem(row, 0, name_item)
            self.task_table.setItem(
                row, 1, QTableWidgetItem(status_text)
            )
            due_date = task.get("due_date")
            self.task_table.setItem(
                row, 2, QTableWidgetItem(due_date or "—")
            )
            assignee_item = QTableWidgetItem(task.get("assignee_name") or "Unassigned")
            assignee_item.setData(Qt.ItemDataRole.UserRole, task.get("assignee_id"))
            self.task_table.setItem(row, 3, assignee_item)
            self.task_table.setItem(
                row, 4, QTableWidgetItem(format_timestamp(task.get("assigned_at")))
            )
            self.task_table.setItem(
                row, 5, QTableWidgetItem(format_timestamp(task.get("completed_at")))
            )
            status_cell = QWidget()
            status_layout = vertical_layout(status_cell, margin=tokens.XS, spacing=0)
            badge = StatusBadge(status_text, STATUS_TONES[status_text])
            status_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignVCenter)
            status_cell.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.task_table.setCellWidget(row, 1, status_cell)

        self.set_task_actions_enabled(True)
        self.student_filter.setEnabled(True)
        self.status_filter.setEnabled(True)
        self.update_completion_button_text()
        self.apply_filters()
        self.progress_changed.emit(
            sum(task_status(task) == "Completed" for task in tasks), len(tasks)
        )

    def populate_student_selectors(self):
        previous_assignee = self.assignee_input.currentData()
        previous_filter = self.student_filter.currentData()

        self.assignee_input.clear()
        self.assignee_input.addItem("Unassigned", None)
        self.student_filter.clear()
        self.student_filter.addItem("All students", None)
        self.student_filter.addItem("Unassigned", -1)
        for member in self.members:
            if member.get("account_role") != "Student":
                continue
            user_id = member["user_id"]
            label = f"{member['name']} ({member['email']})"
            self.assignee_input.addItem(label, user_id)
            self.student_filter.addItem(label, user_id)

        assignee_index = self.assignee_input.findData(previous_assignee)
        if assignee_index >= 0:
            self.assignee_input.setCurrentIndex(assignee_index)
        filter_index = self.student_filter.findData(previous_filter)
        self.student_filter.setCurrentIndex(max(filter_index, 0))

    def apply_filters(self):
        student_id = self.student_filter.currentData()
        status = self.status_filter.currentData()
        for row in range(self.task_table.rowCount()):
            task_id = self.task_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            task = next(item for item in self.tasks if item["id"] == task_id)
            task_student = task.get("assignee_id")
            matches_student = (
                student_id is None
                or (student_id == -1 and task_student is None)
                or task_student == student_id
            )
            matches_status = status == "all" or task_status(task) == status
            self.task_table.setRowHidden(row, not (matches_student and matches_status))

    def add_task(self):
        title = self.task_input.text().strip()

        if not title or self.project_id is None:
            return

        try:
            self.api_client.create_task(
                self.project_id,
                title,
                due_date=(
                    self.due_date_input.date().toString("yyyy-MM-dd")
                    if self.has_due_date.isChecked()
                    else None
                ),
                assignee_id=self.assignee_input.currentData(),
            )

        except httpx.HTTPError as error:
            QMessageBox.warning(
                self,
                "Save Failed",
                f"Could not save task:\n{error}"
            )
            return

        self.task_input.clear()
        self.has_due_date.setChecked(False)
        self.assignee_input.setCurrentIndex(0)
        self.load_tasks()

    def edit_task(self):
        row = self.task_table.currentRow()
        if row < 0 or self.project_id is None:
            return

        task_id = self.task_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        task = next((item for item in self.tasks if item["id"] == task_id), None)
        if task is None:
            return

        dialog = TaskDialog(self, members=self.members, task=task)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            self.api_client.update_task(
                self.project_id,
                task_id,
                **dialog.get_data(),
            )
        except httpx.HTTPError as error:
            QMessageBox.warning(self, "Update Failed", f"Could not update task:\n{error}")
            return

        self.load_tasks()

    def selected_task(self):
        row = self.task_table.currentRow()
        item = self.task_table.item(row, 0) if row >= 0 else None
        if item is None:
            return None
        task_id = item.data(Qt.ItemDataRole.UserRole)
        return next((task for task in self.tasks if task["id"] == task_id), None)

    def advance_status(self):
        if self.project_id is None:
            return

        task = self.selected_task()
        if task is None:
            return

        next_status, _ = NEXT_STATUS[task_status(task)]
        try:
            self.api_client.update_task(
                self.project_id,
                task["id"],
                status=next_status,
            )
        except httpx.HTTPError as error:
            QMessageBox.warning(
                self,
                "Update Failed",
                f"Could not update task:\n{error}"
            )
            return

        self.load_tasks()

    def update_completion_button_text(self):
        task = self.selected_task()
        status = task_status(task) if task else "To Do"
        self.complete_button.setText(NEXT_STATUS[status][1])

    def set_project(self, project):
        self.project_id = project["id"]

        self.project_label.setText(
            f"Tasks for: {project['name']}"
        )

        self.task_input.clear()

        # Retrieve tasks belonging to the selected project
        self.load_tasks()


    def clear_project(self):
        self.project_id = None
        self.project_label.setText("No project selected")
        self.task_input.clear()
        self.tasks = []
        self.members = []
        self.task_table.setRowCount(0)
        self.populate_student_selectors()
        self.status_filter.setCurrentIndex(0)
        self.set_task_actions_enabled(False)
        self.student_filter.setEnabled(False)
        self.status_filter.setEnabled(False)
        self.retry_button.hide()
        self.load_status.hide()
