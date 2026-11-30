import httpx

from datetime import date
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QHBoxLayout
)

from desktop.ui.components import FeedbackLabel
from desktop.ui.layouts import dialog_form, dialog_buttons


class JoinClassDialog(QDialog):

    def __init__(self, api_client, parent=None):
        super().__init__(parent)

        self.api_client = api_client
        self.joined_course = None

        layout, form = dialog_form(
            self,
            "Join Class",
            "Enter the course information to enroll in a class."
        )

        # CRN input
        self.crn = QLineEdit()
        self.crn.setPlaceholderText("Enter course CRN")
        self.crn.setMaxLength(5)

        # Semester dropdown
        self.semester = QComboBox()
        self.semester.addItems(["Spring", "Summer", "Fall"])

        # Year input
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setValue(date.today().year)

        semester_layout = QHBoxLayout()
        semester_layout.addWidget(self.semester)
        semester_layout.addWidget(self.year)

        form.addRow("Course CRN:", self.crn)
        form.addRow("Semester:", semester_layout)

        # Feedback
        self.feedback = FeedbackLabel()
        self.feedback.hide()
        layout.addWidget(self.feedback)

        # Dialog buttons
        actions = dialog_buttons()

        actions.button(
            QDialogButtonBox.StandardButton.Save
        ).setText("Join Class")

        actions.accepted.connect(self.join_class)
        actions.rejected.connect(self.reject)

        layout.addWidget(actions)

    def join_class(self):
        crn = self.crn.text().strip()
        semester = (
            f"{self.semester.currentText()} {self.year.value()}"
        )

        # Validate input
        if not crn.isascii() or not crn.isdigit() or len(crn) != 5:
            self.show_error("CRN must contain five digits.")
            return

        try:
            self.joined_course = self.api_client.join_class(
                crn, semester
            )

        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code

            if code == 404:
                message = "No class found with this CRN and semester."
            elif code == 409:
                message = "You are already enrolled in this class."
            elif code == 403:
                message = "Only students can join classes."
            elif code == 401:
                message = "Your session has expired. Please sign in again."
            elif code == 422:
                message = "Invalid class information."
            else:
                message = "Unable to join class."

            self.show_error(message)
            return

        except httpx.RequestError:
            self.show_error("Unable to connect to the server.")
            return

        # Only close after successful enrollment
        self.accept()

    def show_error(self, message):
        self.feedback.set_feedback(message, "error")
        self.feedback.show()