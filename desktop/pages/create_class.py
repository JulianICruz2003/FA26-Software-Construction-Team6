from PySide6.QtWidgets import (
    QLineEdit, QComboBox,
    QSpinBox, QHBoxLayout
)
from datetime import date
import httpx
from desktop.pages.dashboard import FeaturePage
from desktop.ui.components import FeedbackLabel, button
from desktop.ui.layouts import form_layout
from PySide6.QtCore import Signal


class CreateClassPage(FeaturePage):

    def __init__(self, api_client):
        super().__init__(
            "Create Class",
            "Enter the information for your new class."
        )

        self.api_client = api_client

        # Input fields
        self.course_name = QLineEdit()
        self.course_name.setPlaceholderText("Enter course name")
        self.course_name.setMaxLength(150)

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

        # Form layout
        form = form_layout()

        form.addRow("Course Name:", self.course_name)
        form.addRow("Course CRN:", self.crn)
        semester_layout = QHBoxLayout()
        semester_layout.addWidget(self.semester)
        semester_layout.addWidget(self.year)

        form.addRow("Semester:", semester_layout)

        self.layout_box.insertLayout(2, form)

        # Feedback message
        self.feedback = FeedbackLabel()
        self.layout_box.insertWidget(3, self.feedback)

        # Buttons
        # Create buttons
        create_button = button("Create Class", "primary")
        clear_button = button("Clear", "secondary")
        self.view_button = button("View My Classes", "secondary")

        # Connect callbacks
        create_button.clicked.connect(self.create_class)
        clear_button.clicked.connect(self.clear_form)

        # Horizontal button layout
        actions = QHBoxLayout()
        actions.addWidget(create_button)
        actions.addWidget(clear_button)
        actions.addWidget(self.view_button)
        actions.addStretch()

        # Insert before the existing vertical stretch
        self.layout_box.insertLayout(
            self.layout_box.count() - 1, actions
        )

    def create_class(self):
        course_name = self.course_name.text().strip()
        crn = self.crn.text().strip()
        semester = f"{self.semester.currentText()} {self.year.value()}"

        # Validate input
        if not course_name or not crn:
            self.feedback.set_feedback(
                "Please complete all fields.", "error"
            )
            return

        if not crn.isascii() or not crn.isdigit() or len(crn) != 5:
            self.feedback.set_feedback(
                "CRN must contain five digits.", "error"
            )
            return

        # Send request to backend
        try:
            course = self.api_client.create_class(
                course_name,
                crn,
                semester
            )

        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 409:
                message = "A class with this CRN already exists for this semester."
            elif exc.response.status_code == 403:
                message = "Only professors can create classes."
            elif exc.response.status_code == 401:
                message = "Your session has expired. Please sign in again."
            elif exc.response.status_code == 422:
                message = "Invalid class information."
            else:
                message = "Unable to create class."

            self.feedback.set_feedback(message, "error")
            return

        except httpx.RequestError:
            self.feedback.set_feedback(
                "Unable to connect to the server.", "error"
            )
            return

        self.clear_form()

        self.feedback.set_feedback(
            f"{course['course_name']} created successfully.",
            "success"
        )

    def clear_form(self):
        self.course_name.clear()
        self.crn.clear()
        self.semester.setCurrentIndex(0)
        self.year.setValue(date.today().year)
        self.feedback.clear()