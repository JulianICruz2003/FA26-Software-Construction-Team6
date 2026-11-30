
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDialog,
    QLineEdit,
    QTextEdit,
    QDateEdit,
    QMessageBox,
    QComboBox
)

from desktop.ui import tokens
from desktop.ui.layouts import dialog_buttons, dialog_form


class CreateProjectDialog(QDialog):
    def __init__(self, parent=None, *, classes=()):
        super().__init__(parent)

        layout, form = dialog_form(self, "Create New Project", "Create a standalone project or choose an associated class.")

        # Project name
        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("Enter project name")

        # Project description
        self.description = QTextEdit()
        self.description.setPlaceholderText("Describe your project")
        self.description.setMinimumHeight(tokens.DESCRIPTION_HEIGHT)

        # Deadline
        self.deadline = QDateEdit()
        self.deadline.setCalendarPopup(True)
        self.deadline.setDate(QDate.currentDate())
        self.deadline.setMinimumDate(QDate.currentDate())

        # Team name
        self.team_name = QLineEdit()
        self.team_name.setPlaceholderText("Optional team name")
        self.team_name.setMaxLength(120)

        # Associated class
        self.class_selector = QComboBox()
        self.class_selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.class_selector.setMinimumContentsLength(20)
        self.class_selector.addItem("None - Standalone Project", None)

        for course in classes:
            label = (
                f"{course['course_name']} | "
                f"{course['crn']} | "
                f"{course['semester']}"
            )

            self.class_selector.addItem(label, course["id"])

        # Add fields to the form
        form.addRow("Project Name:", self.project_name)
        form.addRow("Description:", self.description)
        form.addRow("Deadline:", self.deadline)
        form.addRow("Team Name:", self.team_name)
        form.addRow("Associated Class:", self.class_selector)

        # Save and Cancel buttons
        buttons = dialog_buttons()
        layout.addWidget(buttons)

        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)

    def validate_and_accept(self):
        if not self.project_name.text().strip():
            QMessageBox.warning(
                self,
                "Missing Name",
                "Please enter a project name."
            )
            return

        self.accept()

    def get_data(self):
        return {
            "name": self.project_name.text().strip(),
            "description": self.description.toPlainText().strip(),
            "deadline": self.deadline.date().toString("yyyy-MM-dd"),
            "team_name": self.team_name.text().strip() or None,
            "class_id": self.class_selector.currentData()
        }
