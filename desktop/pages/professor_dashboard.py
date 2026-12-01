from collections import Counter

import httpx
from PySide6.QtCore import Qt

from desktop.pages.create_class import CreateClassPage
from desktop.pages.dashboard import DashboardPage
from desktop.pages.professor_classes import MyClassesPage
from desktop.pages.projects import ProjectsPage, projects_for_classes
from desktop.pages.task_progress import TaskProgressPage, refresh_dashboard_tasks
from desktop.task_progress import class_records, project_records
from desktop.ui.components import Card, button, text_label


class ProfessorDashboard(DashboardPage):
    def __init__(self, name, api_client):
        super().__init__(
            "Professor Dashboard",
            name,
            "View the courses you teach and open their project workspaces.",
            (),
            (
                ("View My Classes", "My Classes"),
                ("Create Class", "Create Class"),
                ("View Class Projects", "Class Projects"),
                ("Monitor Project Progress", "Reviews / Progress"),
            ),
            (),
        )
        self.api_client = api_client

        layout = self.widget().layout()
        refresh = button("Refresh Dashboard")
        refresh.clicked.connect(self.refresh)
        layout.insertWidget(2, refresh, alignment=Qt.AlignmentFlag.AlignLeft)
        self.classes_overview = Card("Classes Taught")
        self.projects_overview = Card("Class Projects")
        layout.insertWidget(3, self.classes_overview)
        layout.insertWidget(4, self.projects_overview)
        self.task_overview = Card("Class Project Task Progress")
        layout.insertWidget(5, self.task_overview)

    def refresh(self):
        def add_course_preview(card, course):
            info = f"{course['course_name']} · CRN {course['crn']} · {course['semester']}"
            if counts is not None:
                count = counts[course["id"]]
                info += f" · {count} {'project' if count == 1 else 'projects'}"
            card.body.addWidget(text_label(info, "muted"))

        classes = []
        counts = None
        try:
            classes = class_records(self.api_client.get_classes())
        except (httpx.HTTPError, ValueError) as error:
            classes_error = error
        else:
            classes_error = None

        def loaded_classes():
            if classes_error is not None:
                raise classes_error
            return classes

        def loaded_projects():
            nonlocal counts
            loaded_classes()
            projects = project_records(projects_for_classes(self.api_client, classes))
            counts = Counter(project["class_id"] for project in projects)
            return projects

        projects = self.load_overview(
            self.projects_overview, loaded_projects, "class projects",
            "Your classes have no associated projects yet.", self.add_project_preview,
        )
        self.load_overview(
            self.classes_overview, loaded_classes, "classes taught",
            "You are not teaching any classes yet.", add_course_preview,
        )

        refresh_dashboard_tasks(
            self.task_overview, self.api_client, projects, self.tasks_opened.emit,
            open_project=self.project_opened.emit,
        )

    def add_project_preview(self, card, project):
        super().add_project_preview(card, project)
        course = project.get("course") or {}
        detail = [course.get("course_name"), project.get("team_name")]
        if any(detail):
            card.body.addWidget(text_label(" · ".join(filter(None, detail)), "muted"))

    def feature_pages(self):
        return {
            "My Classes": MyClassesPage(self.api_client),
            "Create Class": CreateClassPage(self.api_client),
            "Class Projects": ProjectsPage(self.api_client, class_projects=True, load_on_init=False),
            "Reviews / Progress": TaskProgressPage(self.api_client),
        }
