import httpx
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLineEdit, QSpinBox

from desktop.ui.components import FeedbackLabel
from desktop.ui.layouts import dialog_buttons, dialog_form


def class_request_error(error, *, deleting=False):
    if isinstance(error, httpx.RequestError):
        return "Unable to connect to the server."
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        if code == 409:
            if deleting:
                return ("Unable to delete this class. Classes containing projects "
                        "cannot be deleted.")
            return "A class with this CRN already exists for this semester."
        messages = {
            401: "Your session has expired. Please sign in again.",
            403: "You do not have permission to manage this class.",
            404: "Class not found.",
            422: "Invalid class information.",
        }
        if code in messages:
            return messages[code]
    if isinstance(error, ValueError):
        return "The server sent an unreadable response. Refresh My Classes to check the result."
    return "Unable to delete class." if deleting else "Unable to update class."


class EditClassDialog(QDialog):
    def __init__(self, parent, api_client, course):
        super().__init__(parent)
        self.api_client = api_client
        self.class_id = course["id"]
        layout, form = dialog_form(self, "Edit Class")

        self.course_name = QLineEdit(course["course_name"])
        self.course_name.setMaxLength(150)
        self.crn = QLineEdit(course["crn"])
        self.crn.setMaxLength(5)
        term, year = course["semester"].split()
        self.semester = QComboBox()
        self.semester.addItems(["Spring", "Summer", "Fall"])
        self.semester.setCurrentText(term)
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setValue(int(year))
        self.year.setAccessibleName("Semester year")
        semester_row = QHBoxLayout()
        semester_row.addWidget(self.semester)
        semester_row.addWidget(self.year)
        self.semester.setAccessibleName("Semester term")

        form.addRow("&Course name", self.course_name)
        form.addRow("C&RN", self.crn)
        form.addRow("Semester", semester_row)

        self.feedback = FeedbackLabel()
        layout.addWidget(self.feedback)
        actions = dialog_buttons()
        actions.accepted.connect(self.save)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)

    def save(self):
        name = self.course_name.text().strip()
        crn = self.crn.text()
        if not name:
            self.feedback.set_feedback("Enter a course name.", "error")
            return
        if len(crn) != 5 or not crn.isascii() or not crn.isdigit():
            self.feedback.set_feedback("CRN must contain five digits.", "error")
            return
        semester = f"{self.semester.currentText()} {self.year.value()}"
        try:
            self.api_client.update_class(self.class_id, name, crn, semester)
        except (httpx.HTTPError, ValueError) as error:
            self.feedback.set_feedback(class_request_error(error), "error")
            return
        self.accept()
