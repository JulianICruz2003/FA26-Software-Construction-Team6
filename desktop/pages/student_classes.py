import httpx

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView
)

from desktop.pages.dashboard import FeaturePage


class StudentClassesPage(FeaturePage):

    def __init__(self, api_client):
        super().__init__(
            "My Classes",
            "View the classes you are enrolled in."
        )

        self.api_client = api_client

        # Classes table
        self.table = QTableWidget()

        self.table.setColumnCount(3)

        self.table.setHorizontalHeaderLabels([
            "Course Name",
            "CRN",
            "Semester"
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

        # Add table to page
        self.layout_box.insertWidget(2, self.table, 1)

        self.layout_box.setStretch(
            self.layout_box.count() - 1, 0
        )

    def load_classes(self):
        self.table.setRowCount(0)

        try:
            classes = self.api_client.get_classes()

        except httpx.HTTPError:
            self.status.setText(
                "Unable to retrieve enrolled classes."
            )
            return

        if not classes:
            self.status.setText(
                "You are not enrolled in any classes yet."
            )
            return

        self.table.setRowCount(len(classes))

        for row, course in enumerate(classes):

            name_item = QTableWidgetItem(
                course["course_name"]
            )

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

        self.status.setText(
            f"Classes enrolled: {len(classes)}"
        )