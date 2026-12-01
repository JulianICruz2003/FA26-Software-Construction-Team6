from PySide6.QtCore import Qt

from desktop.pages.dashboard import DashboardPage
from desktop.pages.projects import ProjectsPage
from desktop.pages.student_classes import StudentClassesPage
from desktop.pages.task_progress import TaskProgressPage, refresh_dashboard_tasks
from desktop.task_progress import class_records, project_records
from desktop.ui.components import Card, button, text_label


class StudentDashboard(DashboardPage):
    def __init__(self, name, api_client, *, student_id=None):
        super().__init__(
            "Student Dashboard",
            name,
            "Find your classes and open your project workspaces.",
            (),
            (
                ("View My Classes", "My Classes"),
                ("Join Class", "Join Class"),
                ("View My Projects", "My Projects"),
                ("View My Tasks", "My Tasks"),
            ),
            (),
        )
        self.api_client = api_client
        self.student_id = student_id

        layout = self.widget().layout()
        refresh = button("Refresh Dashboard")
        refresh.clicked.connect(self.refresh)
        layout.insertWidget(2, refresh, alignment=Qt.AlignmentFlag.AlignLeft)
        self.classes_overview = Card("Enrolled Classes")
        self.projects_overview = Card("Personal Projects")
        layout.insertWidget(3, self.classes_overview)
        layout.insertWidget(4, self.projects_overview)
        self.task_overview = Card("Personal Task Progress")
        layout.insertWidget(5, self.task_overview)

    def refresh(self):
        self.load_overview(
            self.classes_overview, lambda: class_records(self.api_client.get_classes()), "enrolled classes",
            "You are not enrolled in any classes yet.", self.add_course_preview,
        )
        projects = self.load_overview(
            self.projects_overview, lambda: project_records(self.api_client.get_projects()), "personal projects",
            "You have no personal projects yet.", self.add_project_preview,
        )

        refresh_dashboard_tasks(
            self.task_overview, self.api_client, projects, self.tasks_opened.emit,
            personal=True, student_id=self.student_id,
        )

    def add_course_preview(self, card, course):
        card.body.addWidget(text_label(
            f"{course['course_name']} · CRN {course['crn']} · {course['semester']}", "muted"
        ))

    def feature_pages(self):
        return {
            "My Classes": StudentClassesPage(self.api_client),
            "My Projects": ProjectsPage(self.api_client, personal=True, load_on_init=False),
            "My Tasks": TaskProgressPage(self.api_client, personal=True, student_id=self.student_id),
        }
