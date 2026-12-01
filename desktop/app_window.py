"""Main application shell and role-specific navigation."""

import sys

import httpx
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QMainWindow, QStackedWidget, QWidget,QDialog
)
from desktop.dialogs.create_project import CreateProjectDialog, project_operation_error
from desktop.dialogs.join_class_dialog import JoinClassDialog
from desktop.pages.dashboard import FeaturePage
from desktop.pages.professor_dashboard import ProfessorDashboard
from desktop.pages.project_workspace import ProjectWorkspacePage
from desktop.pages.projects import ProjectsPage
from desktop.pages.student_dashboard import StudentDashboard
from desktop.pages.professor_classes import MyClassesPage
from desktop.pages.student_classes import StudentClassesPage
from desktop.services.api_client import ApiClient
from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, Sidebar, button, text_label
from desktop.ui.icons import set_navigation_icon
from desktop.ui.layouts import confirm_removal, vertical_layout


class MainWindow(QMainWindow):
    signed_out = Signal()

    def __init__(self, api_client=None, current_user=None) -> None:
        super().__init__()
        self.api_client = api_client or ApiClient()
        self.current_user = current_user
        self.sign_out_requested = False
        self.current_project = None
        self.setWindowTitle("Miner Project Hub")
        self.setMinimumSize(*tokens.WINDOW_MINIMUM)
        self.resize(*tokens.WINDOW_DEFAULT)

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar = Sidebar("Miner Project Hub")
        sidebar_layout = sidebar.body
        self.pages = QStackedWidget()
        self.page_by_name = {}
        self.navigation_buttons = {}
        self.navigation_group = QButtonGroup(self)
        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(container)

        user = current_user or {}
        role = user.get("account_role")
        dashboard_type = {
            "Student": StudentDashboard,
            "Professor": ProfessorDashboard,
        }.get(role)

        if dashboard_type is None:
            dashboard = FeaturePage(
                "Dashboard unavailable",
                "Your account does not have a supported dashboard role. Sign out "
                "and contact your administrator if this persists.",
            )
            self.add_page("Dashboard", dashboard)
            navigation = ("Dashboard",)
        else:
            dashboard_options = {"student_id": user.get("id")} if role == "Student" else {}
            dashboard = dashboard_type(user.get("name", ""), self.api_client, **dashboard_options)
            dashboard.action_requested.connect(self.navigate)
            self.add_page("Dashboard", dashboard)
            for name, page in dashboard.feature_pages().items():
                self.add_page(name, page)
            self.add_project_pages(student=role == "Student")
            task_page = self.page_by_name["My Tasks" if role == "Student" else "Reviews / Progress"]
            task_page.project_opened.connect(self.show_project_workspace)
            task_page.tasks_opened.connect(self.show_project_tasks)
            dashboard.tasks_opened.connect(self.show_project_tasks)
            self.add_page("Settings", self.build_settings())
            self.page_by_name["My Classes"].add_action(
                "Join Class" if role == "Student" else "Create Class",
                lambda: self.navigate("Join Class" if role == "Student" else "Create Class"),
            )

            dashboard.project_opened.connect(self.show_project_workspace)
            if role == "Student":
                navigation = (
                    "Dashboard", "My Classes", "My Projects", "My Tasks",
                    "Project Workspace", "Settings",
                )
                task_page.add_action("Open Current Project Tasks", self.show_project_tasks)
            else:
                navigation = (
                    "Dashboard", "My Classes", "Class Projects",
                    "Project Workspace", "Reviews / Progress", "Settings",
                )

                self.page_by_name["Class Projects"].project_opened.connect(self.show_project_workspace)
                self.page_by_name["My Classes"].projects_requested.connect(self.show_class_projects)
                self.page_by_name["Create Class"].view_button.clicked.connect(
                    lambda: self.navigate("My Classes")
                )
        self.dashboard_title = dashboard.title

        for name in navigation:
            control = button(name, "nav", checkable=True)
            set_navigation_icon(control, name)
            control.clicked.connect(lambda checked=False, page=name: self.navigate(page))
            self.navigation_group.addButton(control)
            self.navigation_buttons[name] = control
            sidebar_layout.addWidget(control)

        sidebar_layout.addStretch()
        if user.get("name"):
            sidebar_layout.addWidget(text_label(user["name"]))
        if role:
            sidebar_layout.addWidget(text_label(role, "small"))
        self.sign_out_button = button("Sign Out", "nav")
        set_navigation_icon(self.sign_out_button, "Sign Out")
        self.sign_out_button.clicked.connect(self.sign_out)
        sidebar_layout.addWidget(self.sign_out_button)
        self.navigate("Dashboard")

    def add_page(self, name, widget):
        self.page_by_name[name] = widget
        self.pages.addWidget(widget)

    def navigate(self, name, *, class_id=None):
        if name == "Join Class":
            self.show_join_class()
            return
        page = self.page_by_name[name]
        self.pages.setCurrentWidget(page)
        sidebar_name = {
            "Join Class": "My Classes",
            "Create Class": "My Classes",
            "Shared Projects": "Project Workspace",
        }.get(name, name)
        self.navigation_buttons[sidebar_name].setChecked(True)
        if name in ("My Projects", "Shared Projects", "Class Projects"):
            page.load_projects(class_id=class_id)
        if name == "My Classes" and isinstance(page, (MyClassesPage, StudentClassesPage)):
            page.load_classes()

        if name in ("My Tasks", "Reviews / Progress"):
            page.refresh()

        if name == "Dashboard" and isinstance(page, (StudentDashboard, ProfessorDashboard)):
            page.refresh()

    def show_class_projects(self, class_id):
        self.navigate("Class Projects", class_id=class_id)

    def add_project_pages(self, *, student):
        self.project_workspace = ProjectWorkspacePage(self.api_client)
        self.signed_out.connect(self.project_workspace.files_tab.clear_project)
        workspace = QWidget()
        layout = vertical_layout(workspace, spacing=tokens.SM)
        self.project_browser = "My Projects" if student else "Shared Projects"
        browse = button("Browse Projects", "text")
        browse.clicked.connect(lambda: self.navigate(self.project_browser))
        actions = QHBoxLayout()
        actions.setSpacing(tokens.SM)
        actions.addWidget(browse)
        self.edit_project_button = button("Edit Project")
        self.delete_project_button = button("Delete Project", "danger")
        self.edit_project_button.clicked.connect(self.edit_project)
        self.delete_project_button.clicked.connect(self.delete_project)
        for control in (self.edit_project_button, self.delete_project_button):
            control.setEnabled(False)
            actions.addWidget(control)
        actions.addStretch()
        layout.addLayout(actions)
        self.project_feedback = FeedbackLabel()
        self.project_feedback.hide()
        layout.addWidget(self.project_feedback)
        self.project_workspace.team_tab.create_button.setVisible(not student)
        layout.addWidget(self.project_workspace)
        self.add_page("Project Workspace", workspace)

        if not student:
            self.add_page("Shared Projects", ProjectsPage(self.api_client, load_on_init=False))
        self.page_by_name[self.project_browser].project_opened.connect(self.show_project_workspace)

    def show_project_workspace(self, project):
        if project != self.current_project:
            self.project_feedback.hide()
            self.project_workspace.display_project(project)
            self.current_project = project
            self.edit_project_button.setEnabled(True)
            self.delete_project_button.setEnabled(True)
        self.navigate("Project Workspace")

    def edit_project(self):
        if self.current_project is None:
            return
        dialog = CreateProjectDialog(
            self, project=self.current_project, save_changes=self.api_client.update_project,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            current_tab = self.project_workspace.tabs.currentWidget()
            self.show_project_workspace(dialog.updated_project)
            self.project_workspace.tabs.setCurrentWidget(current_tab)

    def delete_project(self):
        if self.current_project is None:
            return
        project = self.current_project
        if not confirm_removal(
            self, f"Delete {project['name']} and its tasks and memberships? "
                  "Remove any shared files before deleting this project.",
            title="Delete Project",
        ):
            return
        try:
            self.api_client.delete_project(project["id"])
        except (httpx.HTTPError, ValueError) as error:
            self.project_feedback.set_feedback(project_operation_error(error), "error")
            self.project_feedback.show()
            return
        self.current_project = None
        self.project_workspace.clear_project()
        self.edit_project_button.setEnabled(False)
        self.delete_project_button.setEnabled(False)
        self.project_feedback.hide()
        self.navigate(self.project_browser)

    def show_project_tasks(self, project=None):
        if isinstance(project, dict):
            if project != self.current_project:
                self.show_project_workspace(project)
            else:
                self.project_workspace.tasks_tab.load_tasks()
        if self.current_project is None:
            self.navigate(self.project_browser)
            return
        self.navigate("Project Workspace")
        self.project_workspace.tabs.setCurrentWidget(self.project_workspace.tasks_tab)

    def show_join_class(self):
        if (self.current_user or {}).get("account_role") != "Student":
            return

        # Navigate to My Classes before opening the dialog
        self.navigate("My Classes")

        dialog = JoinClassDialog(self.api_client, self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.navigate("My Classes")
            feedback = self.page_by_name["My Classes"].enrollment_status
            feedback.set_feedback(f"Successfully joined {dialog.joined_course['course_name']}.", "success")
            feedback.show()

    def build_settings(self):
        page = FeaturePage("Settings", "Check the connection to the API and database.")
        self.connection_status = text_label("Connection unchecked", "muted")
        page.layout_box.insertWidget(2, self.connection_status)
        page.add_action("Check Connection", self.check_connection)
        return page

    def check_connection(self):
        if not self.api_client.check_api():
            self.connection_status.setText("API unavailable. Database check skipped.")
        elif self.api_client.check_database():
            self.connection_status.setText("API and database connected.")
        else:
            self.connection_status.setText("API connected. Database unavailable.")

    def sign_out(self):
        try:
            self.api_client.logout()
        except httpx.HTTPError as exc:
            # ApiClient clears the local token even if the API is unreachable.
            print(f"Sign out request failed: {exc}", file=sys.stderr)
        self.sign_out_requested = True
        self.signed_out.emit()
        self.close()
