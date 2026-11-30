from desktop.pages.dashboard import DashboardPage, FeaturePage
from desktop.pages.create_class import CreateClassPage
from desktop.pages.professor_classes import MyClassesPage

class ProfessorDashboard(DashboardPage):
    def __init__(self, name, api_client):
        self.api_client = api_client

        super().__init__(
            "Professor Dashboard",
            name,
            "Manage your courses, review student projects, and follow project progress.",
            (
                ("Classes Taught", "Class management coming soon"),
                ("Total Class Projects", "Class project counts coming soon"),
                ("Active Projects", "Class project activity coming soon"),
                ("Tasks Requiring Attention", "Progress monitoring coming soon"),
            ),
            (
                ("View My Classes", "My Classes"),
                ("Create Class", "Create Class"),
                ("View Class Projects", "Class Projects"),
                ("Monitor Project Progress", "Reviews / Progress"),
            ),
            (
                ("My Classes", "Class management and enrollment rosters are under development."),
                ("Class Projects", "Project lists for classes you teach are under development."),
                ("Reviews / Progress", "Student task assignments, due dates, and completion "
                 "tracking are under development."),
            ),
        )

    def feature_pages(self):
        return {
            "My Classes": MyClassesPage(self.api_client),
            "Create Class": CreateClassPage(self.api_client),

            "Class Projects": FeaturePage(
                "Class Projects", "Class project lists require class ownership and project "
                "authorization. Select a class here when those features become available."
            ),
            "Reviews / Progress": FeaturePage(
                "Reviews / Progress", "Student assignments, assignment and completion times, "
                "task statuses, due dates, and overall project progress are under development."
            ),
        }
