from collections import Counter

import httpx

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView
)

from desktop.pages.dashboard import FeaturePage
from desktop.pages.projects import projects_for_classes
from desktop.ui.components import FeedbackLabel, button, text_label


class MyClassesPage(FeaturePage):
    projects_requested = Signal(int)

    def __init__(self, api_client):
        super().__init__(
            "My Classes",
            "View and manage the courses you teach."
        )

        self.api_client = api_client

        # Classes table
        self.table = QTableWidget()
        self.table.setColumnCount(4)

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

        # Student roster heading
        self.roster_heading = text_label("Student Roster", "section")

        self.roster_status = text_label(
            "Select a class to view its roster.",
            "muted"
        )

        # Student roster table
        self.roster_table = QTableWidget()

        self.roster_table.setColumnCount(2)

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

        # Connect class selection to roster retrieval
        self.table.itemSelectionChanged.connect(self.load_roster)

    def load_classes(self):
        # Remove previously displayed records
        self.table.setRowCount(0)
        self.project_feedback.hide()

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
        # Clear the previously displayed roster
        self.roster_table.setRowCount(0)

        class_item = self.selected_class()
        self.view_projects.setEnabled(class_item is not None)
        if class_item is None:
            self.roster_status.setText("Select a class to view its roster.")
            return

        class_id = class_item.data(Qt.ItemDataRole.UserRole)
        class_name = class_item.text()

        try:
            students = self.api_client.get_class_roster(class_id)

        except (httpx.HTTPError, ValueError):
            self.roster_status.setText(
                "Unable to retrieve student roster."
            )
            return

        # Populate the roster
        self.roster_table.setRowCount(len(students))

        for index, student in enumerate(students):
            self.roster_table.setItem(
                index, 0,
                QTableWidgetItem(student["name"])
            )

            self.roster_table.setItem(
                index, 1,
                QTableWidgetItem(student["email"])
            )

        self.roster_status.setText(
            f"{class_name} | {len(students)} enrolled students"
        )
