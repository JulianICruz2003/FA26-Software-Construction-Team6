import httpx

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QSizePolicy

from desktop.pages.dashboard import DashboardPage, FeaturePage
from desktop.pages.projects import ProjectsPage
from desktop.pages.student_classes import StudentClassesPage
from desktop.ui.components import Card, FeedbackLabel, button, text_label


class StudentDashboard(DashboardPage):
    project_opened = Signal(dict)

    def __init__(self, name, api_client):
        super().__init__(
            "Student Dashboard",
            name,
            "Find your classes and open your project workspaces.",
            (
                ("Assigned Tasks", "Task assignment coming soon"),
                ("Upcoming Deadlines", "Personal deadlines coming soon"),
            ),
            (
                ("View My Classes", "My Classes"),
                ("Join Class", "Join Class"),
                ("View My Projects", "My Projects"),
                ("View My Tasks", "My Tasks"),
            ),
            (
                ("My Tasks", "Assigned tasks and their due dates are under development. "
                 "You can still open a project's Tasks tab."),
            ),
        )
        self.api_client = api_client

        layout = self.widget().layout()
        refresh = button("Refresh Dashboard")
        refresh.clicked.connect(self.refresh)
        layout.insertWidget(2, refresh, alignment=Qt.AlignmentFlag.AlignLeft)
        self.classes_overview = Card("Enrolled Classes")
        self.projects_overview = Card("Personal Projects")
        layout.insertWidget(3, self.classes_overview)
        layout.insertWidget(4, self.projects_overview)

    def refresh(self):
        self.load_overview(
            self.classes_overview, self.api_client.get_classes, "enrolled classes",
            "You are not enrolled in any classes yet.", self.add_course_preview,
        )
        self.load_overview(
            self.projects_overview, self.api_client.get_projects, "personal projects",
            "You have no personal projects yet.", self.add_project_preview,
        )

    def load_overview(self, card, fetch, label, empty_message, add_preview):
        while card.body.count() > 1:
            widget = card.body.takeAt(1).widget()
            widget.hide()
            widget.deleteLater()

        status = FeedbackLabel(f"Loading {label}…")
        card.body.addWidget(status)
        card.repaint()
        try:
            records = fetch()
        except (httpx.HTTPError, ValueError):
            status.set_feedback(f"Could not load {label}. Select Refresh Dashboard to retry.", "error")
            return

        status.set_feedback(f"Total {label}: {len(records)}", "info")
        if not records:
            card.body.addWidget(text_label(empty_message, "muted"))
        for record in records[:3]:
            add_preview(card, record)

    def add_course_preview(self, card, course):
        card.body.addWidget(text_label(
            f"{course['course_name']} · CRN {course['crn']} · {course['semester']}", "muted"
        ))

    def add_project_preview(self, card, project):
        name = project["name"]
        preview = name if len(name) <= 45 else f"{name[:42].rstrip()}…"
        control = button(f"Open {preview.replace('&', '&&')}", "text")
        control.setAccessibleName(f"Open {name}")
        control.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        control.clicked.connect(lambda: self.project_opened.emit(project))
        card.body.addWidget(control, alignment=Qt.AlignmentFlag.AlignLeft)

    def feature_pages(self):
        return {
            "My Classes": StudentClassesPage(self.api_client),
            "My Projects": ProjectsPage(self.api_client, personal=True, load_on_init=False),
            "My Tasks": FeaturePage(
                "My Tasks", "Your assigned tasks, project names, statuses, and due dates "
                "will appear here when task assignment is available."
            ),
        }
