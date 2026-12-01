from collections import Counter

import httpx

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QLineEdit,
    QAbstractItemView,
    QHBoxLayout,
    QDialog,
)

from desktop.dialogs.edit_class import EditClassDialog, class_request_error
from desktop.pages.dashboard import FeaturePage
from desktop.pages.projects import projects_for_classes
from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, button, text_label
from desktop.ui.layouts import confirm_removal, dialog_form, form_layout


ENROLLMENT_CODE_ROLE = Qt.ItemDataRole.UserRole + 1


class RosterRequestSignals(QObject):
    finished = Signal(int, object)


class RosterRequest(QRunnable):
    def __init__(self, fetch_roster, class_id):
        super().__init__()
        self.fetch_roster = fetch_roster
        self.class_id = class_id
        self.signals = RosterRequestSignals()

    def run(self):
        try:
            students = self.fetch_roster(self.class_id)
        except (httpx.HTTPError, ValueError):
            students = None
        self.signals.finished.emit(self.class_id, students)


class MyClassesPage(FeaturePage):
    projects_requested = Signal(int)

    def __init__(self, api_client):
        super().__init__(
            "My Classes",
            "View and manage the courses you teach.",
            scrollable=True,
        )

        self.api_client = api_client

        # Classes table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setAccessibleName("Classes taught")

        self.table.setHorizontalHeaderLabels([
            "Course Name",
            "CRN",
            "Semester",
            "Projects",
        ])

        # Prevent direct editing
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        # Select an entire class row
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        # Table appearance
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        # Add the table to the page
        self.layout_box.insertWidget(2, self.table, 1)
        self.layout_box.setStretch(
            self.layout_box.count() - 1, 0
        )

        self.project_feedback = FeedbackLabel()
        self.project_feedback.hide()
        self.view_projects = button("View Selected Class Projects", "secondary")
        self.view_projects.setEnabled(False)
        self.view_projects.clicked.connect(self.open_class_projects)
        self.layout_box.insertWidget(3, self.project_feedback)
        self.layout_box.insertWidget(4, self.view_projects, alignment=Qt.AlignmentFlag.AlignLeft)

        self.enrollment_code = QLineEdit()
        self.enrollment_code.setReadOnly(True)
        self.enrollment_code.setPlaceholderText("Select a class to view its code")
        code_form = form_layout()
        code_form.addRow("&Enrollment code", self.enrollment_code)
        self.layout_box.insertLayout(self.layout_box.count() - 1, code_form)

        # Student roster heading
        self.roster_heading = text_label("Student Roster", "section")

        self.roster_status = text_label(
            "Select a class to view its roster.",
            "muted"
        )

        # Student roster table
        self.roster_table = QTableWidget()

        self.roster_table.setColumnCount(2)
        self.roster_table.setAccessibleName("Student roster")

        self.roster_table.setHorizontalHeaderLabels([
            "Student Name",
            "Email"
        ])

        self.roster_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.roster_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.roster_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.roster_table.verticalHeader().setVisible(False)
        self.roster_table.setAlternatingRowColors(True)

        self.roster_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        # Add roster components before the final layout stretch
        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.roster_heading
        )

        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.roster_status
        )

        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.roster_table,
            1
        )

        self.details_button = button("View Details")
        self.edit_button = button("Edit Class")
        self.delete_button = button("Delete Class", "danger")
        self.management_buttons = (self.details_button, self.edit_button, self.delete_button)
        self.details_button.clicked.connect(self.view_details)
        self.edit_button.clicked.connect(self.edit_class)
        self.delete_button.clicked.connect(self.delete_class)

        actions = QHBoxLayout()
        actions.setSpacing(tokens.SM)
        for control in self.management_buttons:
            control.setEnabled(False)
            actions.addWidget(control)
        actions.addStretch()
        self.layout_box.insertLayout(5, actions)
        self.management_feedback = FeedbackLabel()
        self.management_feedback.hide()
        self.layout_box.insertWidget(6, self.management_feedback)

        # Connect class selection to roster retrieval
        self.roster_request_pending = False
        self.roster_timer = QTimer(self)
        self.roster_timer.setInterval(5000)
        self.roster_timer.timeout.connect(self.load_roster)
        self.table.itemSelectionChanged.connect(self.show_selected_class)

    def showEvent(self, event):
        super().showEvent(event)
        self.load_roster()
        self.update_roster_timer()

    def hideEvent(self, event):
        self.roster_timer.stop()
        super().hideEvent(event)

    def update_roster_timer(self):
        if self.isVisible() and self.table.selectionModel().hasSelection():
            self.roster_timer.start()
        else:
            self.roster_timer.stop()

    def show_selected_class(self):
        item = self.selected_class()
        self.view_projects.setEnabled(item is not None)
        for control in self.management_buttons:
            control.setEnabled(item is not None)
        code = item.data(ENROLLMENT_CODE_ROLE) if item is not None else None
        self.enrollment_code.setText(code or "")
        self.roster_table.setRowCount(0)
        message = "Loading student roster…" if item is not None else "Select a class to view its roster."
        self.roster_status.setText(message)
        self.load_roster()
        self.update_roster_timer()

    def load_classes(self):
        # Remove previously displayed records
        self.table.clearSelection()
        self.table.setRowCount(0)
        self.project_feedback.hide()
        self.management_feedback.hide()

        try:
            classes = self.api_client.get_classes()

        except (httpx.HTTPError, ValueError):
            self.status.setText("Unable to retrieve classes.")
            return

        if not classes:
            self.status.setText("You have not created any classes yet.")
            return

        try:
            counts = Counter(
                project["class_id"] for project in projects_for_classes(self.api_client, classes)
            )
        except (httpx.HTTPError, ValueError):
            counts = None
            self.project_feedback.set_feedback(
                "Could not load project counts. Reopen My Classes to retry.", "error"
            )
            self.project_feedback.show()

        self.table.setRowCount(len(classes))

        for row, course in enumerate(classes):

            name_item = QTableWidgetItem(course["course_name"])

            # Store the class ID for future roster access
            name_item.setData(
                Qt.ItemDataRole.UserRole,
                course["id"]
            )

            name_item.setData(ENROLLMENT_CODE_ROLE, course.get("enrollment_code"))
            self.table.setItem(row, 0, name_item)

            self.table.setItem(
                row, 1, QTableWidgetItem(course["crn"])
            )

            self.table.setItem(
                row, 2, QTableWidgetItem(course["semester"])
            )

            count = str(counts[course["id"]]) if counts is not None else "—"
            self.table.setItem(row, 3, QTableWidgetItem(count))

        self.status.setText(
            f"Classes taught: {len(classes)}"
        )

    def selected_class(self):
        rows = self.table.selectionModel().selectedRows()
        return self.table.item(rows[0].row(), 0) if rows else None

    def open_class_projects(self):
        class_item = self.selected_class()
        if class_item is not None:
            self.projects_requested.emit(class_item.data(Qt.ItemDataRole.UserRole))

    def load_roster(self):
        class_item = self.selected_class()
        if class_item is None or not self.isVisible() or self.roster_request_pending:
            return

        request = RosterRequest(
            self.api_client.get_class_roster,
            class_item.data(Qt.ItemDataRole.UserRole),
        )
        request.signals.finished.connect(self.show_roster, Qt.ConnectionType.QueuedConnection)
        self.roster_request_pending = True
        QThreadPool.globalInstance().start(request)

    @Slot(int, object)
    def show_roster(self, class_id, students):
        self.roster_request_pending = False
        class_item = self.selected_class()
        if class_item is None or not self.isVisible():
            return
        if class_item.data(Qt.ItemDataRole.UserRole) != class_id:
            self.load_roster()
            return
        if students is None:
            self.roster_table.setRowCount(0)
            self.roster_status.setText(
                "Unable to retrieve student roster."
            )
            return

        # Populate the roster
        self.roster_table.setRowCount(len(students))

        for index, student in enumerate(students):
            for column, field in enumerate(("name", "email")):
                item = self.roster_table.item(index, column)
                if item is None:
                    self.roster_table.setItem(index, column, QTableWidgetItem(student[field]))
                else:
                    item.setText(student[field])

        student_count = len(students)
        student_label = "student" if student_count == 1 else "students"
        self.roster_status.setText(f"{class_item.text()} | {student_count} enrolled {student_label}")

    def show_management_feedback(self, message, tone):
        self.management_feedback.set_feedback(message, tone)
        self.management_feedback.show()

    def view_details(self):
        item = self.selected_class()
        if item is None:
            return
        class_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            course = next(
                (course for course in self.api_client.get_classes() if course["id"] == class_id),
                None,
            )
            if course is None:
                self.load_classes()
                self.show_management_feedback("Class not found.", "error")
                return
            students = self.api_client.get_class_roster(class_id)
        except (httpx.HTTPError, ValueError):
            self.show_management_feedback("Unable to retrieve class details.", "error")
            return

        try:
            project_count = str(len(projects_for_classes(self.api_client, [course])))
        except (httpx.HTTPError, ValueError):
            project_count = "Unavailable"

        self.management_feedback.hide()
        dialog = QDialog(self)
        layout, form = dialog_form(dialog, "Class Details")
        for label, value in (
            ("Course name", course["course_name"]),
            ("CRN", course["crn"]),
            ("Semester", course["semester"]),
            ("Enrolled students", str(len(students))),
            ("Associated projects", project_count),
        ):
            form.addRow(label, text_label(value))
        close = button("Close")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    def edit_class(self):
        item = self.selected_class()
        if item is None:
            return
        row = item.row()
        course = {
            "id": item.data(Qt.ItemDataRole.UserRole),
            "course_name": item.text(),
            "crn": self.table.item(row, 1).text(),
            "semester": self.table.item(row, 2).text(),
        }
        dialog = EditClassDialog(self, self.api_client, course)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_classes()
            self.show_management_feedback("Class updated successfully.", "success")

    def delete_class(self):
        item = self.selected_class()
        if item is None:
            return
        class_id = item.data(Qt.ItemDataRole.UserRole)
        if not confirm_removal(
            self,
            f"Delete {item.text()}? This also removes its student enrollment records. "
            "This action cannot be undone. Classes containing projects cannot be deleted.",
            title="Delete Class",
        ):
            return

        try:
            self.api_client.delete_class(class_id)
        except httpx.HTTPError as error:
            self.show_management_feedback(class_request_error(error, deleting=True), "error")
            return

        self.load_classes()
        self.show_management_feedback("Class deleted successfully.", "success")
