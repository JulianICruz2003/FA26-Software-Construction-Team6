from desktop.pages.workspace.tasks import TasksTab
from PySide6.QtWidgets import (
    QWidget,
    QTabWidget,
)

from desktop.pages.workspace.overview import OverviewTab

from desktop.pages.workspace.files import FilesTab
from desktop.pages.workspace.team import TeamTab
from desktop.ui import tokens
from desktop.ui.components import PageHeader, text_label
from desktop.ui.layouts import vertical_layout

class ProjectWorkspacePage(QWidget):
    def __init__(self, api_client):
        super().__init__()

        layout = vertical_layout(self, margin=0, spacing=tokens.SM)
        header = PageHeader("Project Workspace")
        self.title = header.title
        self.project_id = text_label("No project selected", "muted")
        layout.addWidget(header)
        layout.addWidget(self.project_id)

        # Create tab navigation
        self.tabs = QTabWidget()

        # Overview tab
        self.overview = OverviewTab()
        self.tabs.addTab(self.overview, "Overview")

        # Tasks tab
        self.tasks_tab = TasksTab(api_client)
        self.tasks_tab.progress_changed.connect(self.overview.set_task_progress)
        self.tabs.addTab(self.tasks_tab, "Tasks")

        # Files tab
        self.files_tab = FilesTab(api_client)
        self.tabs.addTab(self.files_tab, "Files")

        # Team tab
        self.team_tab = TeamTab(api_client)
        self.tabs.addTab(self.team_tab, "Team")


        # Placeholder tabs
        tab_names = [
            "Diagrams",
            "Activity"
        ]

        for name in tab_names:
            tab = QWidget()
            tab_layout = vertical_layout(tab, margin=tokens.LG)

            label = text_label(
                f"{name} features will be implemented here."
            )

            tab_layout.addWidget(label)
            tab_layout.addStretch()

            self.tabs.addTab(tab, name)

        layout.addWidget(self.tabs)

    def display_project(self, project):
        self.title.setText(project["name"])

        self.project_id.setText(
            f"Project ID: {project['id']}"
        )

        # Pass the selected project to the Overview tab
        self.overview.set_project(project)
        self.tasks_tab.set_project(project)
        self.files_tab.set_project(project)
        self.team_tab.set_project(project)

        self.tabs.setCurrentIndex(0)


    def clear_project(self):
        self.title.setText("Project Workspace")
        self.project_id.setText("No project selected")
        self.overview.set_project({})
        self.overview.task_status.setText("Open a project to view its tasks.")
        self.overview.progress.hide()
        self.tasks_tab.clear_project()
        self.files_tab.clear_project()
        self.team_tab.clear_project()
        self.tabs.setCurrentIndex(0)
