import httpx

from uuid import UUID

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLineEdit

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
            "Enter the enrollment code shared by your professor."
        )

        self.enrollment_code = QLineEdit()
        form.addRow("&Enrollment code", self.enrollment_code)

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
        try:
            code = UUID(self.enrollment_code.text().strip())
            if code.version != 4:
                raise ValueError
        except ValueError:
            self.show_error("Enter a valid enrollment code.")
            return

        try:
            self.joined_course = self.api_client.join_class(str(code))

        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code

            if code == 404:
                message = "No class found with this enrollment code."
            elif code == 409:
                message = "You are already enrolled in this class."
            elif code == 403:
                message = "Only students can join classes."
            elif code == 401:
                message = "Your session has expired. Please sign in again."
            elif code == 422:
                message = "Enter a valid enrollment code."
            else:
                message = "Unable to join class."

            self.show_error(message)
            return

        except httpx.RequestError:
            self.show_error("Unable to connect to the server.")
            return

        except ValueError:
            self.show_error("Unable to read the server response. Refresh My Classes to check your enrollment.")
            return

        # Only close after successful enrollment
        self.accept()

    def show_error(self, message):
        self.feedback.set_feedback(message, "error")
        self.feedback.show()
