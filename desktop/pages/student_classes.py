from html import escape

import httpx

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView
)

from desktop.pages.dashboard import FeaturePage
from desktop.ui.components import FeedbackLabel, button
from desktop.ui.layouts import confirm_removal


class StudentClassesPage(FeaturePage):

    def __init__(self, api_client):
        super().__init__(
            "My Classes",
            "View the classes you are enrolled in."
        )

        self.api_client = api_client
        self.layout_box.removeWidget(self.status)
        self.status.deleteLater()
        self.status = FeedbackLabel()
        self.layout_box.insertWidget(1, self.status)
        self.enrollment_status = FeedbackLabel()
        self.enrollment_status.hide()
        self.layout_box.insertWidget(2, self.enrollment_status)
        self.add_action("Refresh Classes", self.load_classes)

        # Classes table
        self.table = QTableWidget()

        self.table.setColumnCount(4)
        self.table.setAccessibleName("Enrolled classes and personal projects")

        self.table.setHorizontalHeaderLabels([
            "Course Name",
            "CRN",
            "Semester",
            "My Projects"
        ])

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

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

        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        # Add table to page
        self.layout_box.insertWidget(3, self.table, 1)

        self.layout_box.setStretch(
            self.layout_box.count() - 1, 0
        )

        self.leave_button = button("Leave Class", "danger")
        self.leave_button.setEnabled(False)
        self.leave_button.clicked.connect(self.leave_class)
        self.table.itemSelectionChanged.connect(self.update_leave_action)
        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.leave_button,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )

    def update_leave_action(self):
        self.leave_button.setEnabled(bool(self.table.selectionModel().selectedRows()))

    def leave_class(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return

        course = self.table.item(selected[0].row(), 0)
        class_id = course.data(Qt.ItemDataRole.UserRole)
        name = course.text()
        if not confirm_removal(self, f"Leave {name}?", title="Leave Class", action="Leave Class"):
            return

        try:
            self.api_client.leave_class(class_id)
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 404:
                self.load_classes()
                message = "You are no longer enrolled in this class."
            elif code == 401:
                message = "Your session has expired. Please sign in again."
            elif code == 403:
                message = "Only students can leave classes."
            else:
                message = "Unable to leave class. Refresh My Classes to check your enrollment."
            self.enrollment_status.set_feedback(message, "error")
        except httpx.RequestError:
            self.enrollment_status.set_feedback(
                "Unable to connect to the server. Refresh My Classes to check your enrollment.", "error"
            )
        else:
            self.load_classes()
            self.enrollment_status.set_feedback(f"You left {name}.", "success")
        self.enrollment_status.show()

    def load_classes(self):
        self.enrollment_status.hide()
        self.table.setRowCount(0)
        self.status.set_feedback("Loading enrolled classes…", "info")
        self.status.repaint()
        try:
            classes = self.api_client.get_classes()
        except (httpx.HTTPError, ValueError):
            self.status.set_feedback("Could not load enrolled classes. Select Refresh Classes to retry.", "error")
            return

        if not classes:
            self.status.set_feedback("You are not enrolled in any classes yet.", "info")
            return

        project_names = {}
        try:
            for project in self.api_client.get_projects():
                project_names.setdefault(project.get("class_id"), []).append(project["name"])
        except (httpx.HTTPError, ValueError):
            project_names = None

        self.table.setRowCount(len(classes))
        for row, course in enumerate(classes):
            name_item = QTableWidgetItem(course["course_name"])
            name_item.setData(Qt.ItemDataRole.UserRole, course["id"])
            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, QTableWidgetItem(course["crn"]))
            self.table.setItem(row, 2, QTableWidgetItem(course["semester"]))
            if project_names is None:
                names = "Unavailable"
            else:
                names = ", ".join(project_names.get(course["id"], ())) or "No personal projects"
            projects_item = QTableWidgetItem(names)
            projects_item.setToolTip(f"<p>{escape(names)}</p>")
            self.table.setItem(row, 3, projects_item)
        self.table.resizeRowsToContents()

        count = f"Classes enrolled: {len(classes)}"
        if project_names is None:
            self.status.set_feedback(f"{count}. Could not load projects. Select Refresh Classes to retry.", "error")
        else:
            self.status.set_feedback(count, "info")
