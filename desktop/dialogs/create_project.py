
import httpx

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QLineEdit,
    QTextEdit,
    QDateEdit,
    QMessageBox,
    QComboBox
)

from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel
from desktop.ui.layouts import dialog_buttons, dialog_form


class CreateProjectDialog(QDialog):
    def __init__(self, parent=None, *, classes=(), project=None, save_changes=None):
        super().__init__(parent)

        self.project = project
        self.save_changes = save_changes
        self.updated_project = None
        if project is None:
            layout, form = dialog_form(
                self, "Create New Project", "Create a standalone project or choose an associated class.",
            )
        else:
            layout, form = dialog_form(self, "Edit Project")

        # Project name
        self.project_name = QLineEdit()
        self.project_name.setMaxLength(120)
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
        if project is None:
            form.addRow("Associated Class:", self.class_selector)
        else:
            self.project_name.setText(project["name"])
            self.description.setPlainText(project.get("description") or "")
            self.team_name.setText(project.get("team_name") or "")
            self.deadline.setMinimumDate(QDate(100, 1, 1))
            self.has_deadline = QCheckBox("Set project deadline")
            self.has_deadline.setChecked(bool(project.get("deadline")))
            if project.get("deadline"):
                self.deadline.setDate(QDate.fromString(project["deadline"], "yyyy-MM-dd"))
            self.deadline.setEnabled(self.has_deadline.isChecked())
            self.has_deadline.toggled.connect(self.deadline.setEnabled)
            form.insertRow(2, self.has_deadline)
            self.feedback = FeedbackLabel()
            layout.addWidget(self.feedback)

        # Save and Cancel buttons
        buttons = dialog_buttons()
        layout.addWidget(buttons)

        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)

    def validate_and_accept(self):
        if self.project is not None:
            changes = self.get_data()
            if not changes["name"] or len(changes["description"]) > 500:
                self.feedback.set_feedback("Enter a name and keep the description to 500 characters.", "error")
                return
            try:
                self.updated_project = self.save_changes(self.project["id"], **changes)
            except (httpx.HTTPError, ValueError) as error:
                self.feedback.set_feedback(project_operation_error(error), "error")
                return
            self.accept()
            return

        if not self.project_name.text().strip():
            QMessageBox.warning(
                self,
                "Missing Name",
                "Please enter a project name."
            )
            return

        self.accept()

    def get_data(self):
        fields = {
            "name": self.project_name.text().strip(),
            "description": self.description.toPlainText().strip(),
            "deadline": self.deadline.date().toString("yyyy-MM-dd"),
            "team_name": self.team_name.text().strip() or None,
        }
        if self.project is None:
            fields["class_id"] = self.class_selector.currentData()
        elif not self.has_deadline.isChecked():
            fields["deadline"] = None
        return fields


def project_operation_error(error):
    if isinstance(error, httpx.HTTPStatusError):
        return {
            401: "Your session has expired. Sign in again.",
            403: "Only the project owner or teaching professor can manage this project.",
            404: "The project is no longer available.",
            409: "The project still has dependent records. Remove shared files first.",
            422: "The project details were invalid.",
        }.get(error.response.status_code, "The server could not complete the project operation.")
    if isinstance(error, httpx.RequestError):
        return "Unable to connect to the server."
    return "The server returned an invalid response."
