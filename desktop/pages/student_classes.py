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
from desktop.ui.components import FeedbackLabel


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
        self.join_status = FeedbackLabel()
        self.join_status.hide()
        self.layout_box.insertWidget(2, self.join_status)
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

    def load_classes(self):
        self.join_status.hide()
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
