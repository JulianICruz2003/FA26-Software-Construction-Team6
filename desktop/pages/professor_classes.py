import httpx

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QHBoxLayout,
    QMessageBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QDialogButtonBox
)

from desktop.pages.dashboard import FeaturePage
from desktop.ui.components import text_label, button


class MyClassesPage(FeaturePage):

    def __init__(self, api_client):
        super().__init__(
            "My Classes",
            "View and manage the courses you teach."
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

        # Add the table to the page
        self.layout_box.insertWidget(2, self.table, 1)
        self.layout_box.setStretch(
            self.layout_box.count() - 1, 0
        )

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
        details_button = button("View Details", "secondary")
        edit_button = button("Edit Class", "secondary")
        delete_button = button("Delete Class", "secondary")

        details_button.clicked.connect(self.view_details)
        edit_button.clicked.connect(self.edit_class)
        delete_button.clicked.connect(self.delete_class)

        actions = QHBoxLayout()

        actions.addWidget(details_button)
        actions.addWidget(edit_button)
        actions.addWidget(delete_button)
        actions.addStretch()

        self.layout_box.insertLayout(3, actions)

    def load_classes(self):
        # Remove previously displayed records
        self.table.setRowCount(0)

        try:
            classes = self.api_client.get_classes()

        except httpx.HTTPError:
            self.status.setText("Unable to retrieve classes.")
            return

        if not classes:
            self.status.setText("You have not created any classes yet.")
            return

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

        self.status.setText(
            f"Classes taught: {len(classes)}"
        )

    def load_roster(self):
        # Clear the previously displayed roster
        self.roster_table.setRowCount(0)

        selected_rows = self.table.selectionModel().selectedRows()

        if not selected_rows:
            self.roster_status.setText(
                "Select a class to view its roster."
            )
            return

        row = selected_rows[0].row()

        # Retrieve the selected class information
        class_item = self.table.item(row, 0)

        if class_item is None:
            return

        class_id = class_item.data(Qt.ItemDataRole.UserRole)
        class_name = class_item.text()

        try:
            students = self.api_client.get_class_roster(class_id)

        except httpx.HTTPError:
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
    def get_selected_class(self):
        selected_rows = self.table.selectionModel().selectedRows()

        if not selected_rows:
            QMessageBox.warning(
                self,
                "Class Management",
                "Please select a class first."
            )
            return None

        row = selected_rows[0].row()

        return {
            "id": self.table.item(row, 0).data(
                Qt.ItemDataRole.UserRole
            ),
            "course_name": self.table.item(row, 0).text(),
            "crn": self.table.item(row, 1).text(),
            "semester": self.table.item(row, 2).text()
        }
    def view_details(self):
        course = self.get_selected_class()

        if course is None:
            return

        try:
            students = self.api_client.get_class_roster(
                course["id"]
            )

        except httpx.HTTPError:
            QMessageBox.warning(
                self,
                "Error",
                "Unable to retrieve class details."
            )
            return

        QMessageBox.information(
            self,
            "Class Details",
            f"Course Name: {course['course_name']}\n"
            f"CRN: {course['crn']}\n"
            f"Semester: {course['semester']}\n"
            f"Enrolled Students: {len(students)}"
        )
    def edit_class(self):
        course = self.get_selected_class()

        if course is None:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Class")
        dialog.setMinimumWidth(400)

        layout = QFormLayout(dialog)

        name_input = QLineEdit(course["course_name"])
        crn_input = QLineEdit(course["crn"])
        semester_input = QLineEdit(course["semester"])

        layout.addRow("Course Name:", name_input)
        layout.addRow("CRN:", crn_input)
        layout.addRow("Semester:", semester_input)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        layout.addRow(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            self.api_client.update_class(
                course["id"],
                name_input.text().strip(),
                crn_input.text().strip(),
                semester_input.text().strip()
            )

        except httpx.HTTPError:
            QMessageBox.warning(
                self,
                "Error",
                "Unable to update class. Check your information."
            )
            return

        QMessageBox.information(
            self,
            "Success",
            "Class updated successfully."
        )

        self.load_classes()
    def delete_class(self):
        course = self.get_selected_class()

        if course is None:
            return

        confirmation = QMessageBox.question(
            self,
            "Delete Class",
            f"Are you sure you want to delete "
            f"{course['course_name']}?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            self.api_client.delete_class(course["id"])

        except httpx.HTTPStatusError as exc:
            QMessageBox.warning(
                self,
                "Error",
                str(exc.response.json().get(
                    "detail", "Unable to delete class."
                ))
            )
            return

        except httpx.RequestError:
            QMessageBox.warning(
                self,
                "Error",
                "Unable to connect to the server."
            )
            return

        QMessageBox.information(
            self,
            "Success",
            "Class deleted successfully."
        )

        self.load_classes()