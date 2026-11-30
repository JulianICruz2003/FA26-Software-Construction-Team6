from html import escape

import httpx

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QWidget,
)

from desktop.dialogs.create_project import CreateProjectDialog
from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, PageHeader, ProjectCard, button, set_style_property
from desktop.ui.layouts import vertical_layout


class ProjectsPage(QWidget):
    project_opened = Signal(dict)

    def __init__(self, api_client, *, personal=False, load_on_init=True):
        super().__init__()
        self.api_client = api_client
        self.personal = personal
        self.has_loaded = False
        self.load_failed = False
        layout = vertical_layout(self)
        title = "My Projects" if personal else "Projects"
        layout.addWidget(PageHeader(title))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(tokens.SM)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search projects…")
        self.search.setAccessibleName("Search projects")
        self.search.setClearButtonEnabled(True)
        self.create_button = button("New Project", "primary")
        self.refresh_button = button("Refresh")
        self.refresh_button.clicked.connect(self.load_projects)
        self.class_filter = QComboBox()
        self.class_filter.setAccessibleName("Filter projects by class")
        self.class_filter.addItem("All classes and standalone projects", "all")
        self.class_filter.addItem("Standalone projects", None)
        self.class_filter.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.class_filter.setMinimumContentsLength(16)
        layout.addWidget(self.class_filter)

        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(self.create_button)
        layout.addLayout(toolbar)

        self.load_status = FeedbackLabel("Project list has not loaded yet.")
        layout.addWidget(self.load_status)
        self.project_list = QListWidget()
        self.project_list.setProperty("uiSurface", "projects")
        self.project_list.setSpacing(tokens.XS)
        self.project_list.setAccessibleName(title)
        layout.addWidget(self.project_list, 1)

        self.search.textChanged.connect(self.filter_projects)
        self.class_filter.currentIndexChanged.connect(self.filter_projects)
        self.create_button.clicked.connect(self.create_project)
        self.project_list.itemDoubleClicked.connect(self.open_selected_project)
        self.project_list.itemSelectionChanged.connect(self.refresh_selection)
        self.project_list.installEventFilter(self)
        self.card_resize_timer = QTimer(self)
        self.card_resize_timer.setSingleShot(True)
        self.card_resize_timer.timeout.connect(self.resize_cards)
        self.project_list.viewport().installEventFilter(self)
        if load_on_init:
            self.load_projects()

    def eventFilter(self, watched, event):
        if (
            watched is self.project_list
            and event.type() == QEvent.Type.KeyPress
            and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        ):
            self.open_current_project()
            return True
        if watched is self.project_list.viewport() and event.type() == QEvent.Type.Resize:
            self.card_resize_timer.start(0)
        return super().eventFilter(watched, event)

    def resize_cards(self):
        width = max(1, self.project_list.viewport().width() - 2 * self.project_list.spacing())
        for row in range(self.project_list.count()):
            item = self.project_list.item(row)
            card = self.project_list.itemWidget(item)
            if card is not None:
                height = max(card.sizeHint().height(), card.heightForWidth(width))
                item.setSizeHint(QSize(width, height))

    def refresh_selection(self):
        for row in range(self.project_list.count()):
            item = self.project_list.item(row)
            card = self.project_list.itemWidget(item)
            if card is not None:
                set_style_property(card, "uiSelected", item.isSelected())

    def filter_projects(self):
        query = self.search.text().strip().casefold()
        selected_class = self.class_filter.currentData()
        matches = 0
        for row in range(self.project_list.count()):
            item = self.project_list.item(row)
            project = item.data(Qt.ItemDataRole.UserRole)
            course = project.get("course") or {}
            searchable = (
                project["name"], project.get("description"), project.get("team_name"),
                course.get("course_name"), course.get("crn"), course.get("semester"),
            )
            matches_class = selected_class == "all" or selected_class == project.get("class_id")
            visible = matches_class and any(query in value.casefold() for value in searchable if value)
            item.setHidden(not visible)
            matches += visible
        if self.has_loaded and not self.load_failed:
            empty = "You have no personal projects yet." if self.personal else "No projects available yet."
            no_match = (
                "No projects match your search." if selected_class == "all"
                else "No projects match your filters."
            )
            message = no_match if self.project_list.count() else empty
            self.load_status.set_feedback(message, "info")
            self.load_status.setVisible(not matches)

    def load_projects(self):
        self.load_status.set_feedback("Loading projects…", "info")
        self.load_status.show()
        self.load_status.repaint()
        self.project_list.clear()
        try:
            projects = self.api_client.get_projects()
        except (httpx.HTTPError, ValueError):
            self.load_failed = True
            self.load_status.set_feedback("Could not load projects. Select Refresh to retry.", "error")
            self.load_status.show()
            return

        self.has_loaded = True
        self.load_failed = False
        selected_class = self.class_filter.currentData()
        courses = {}
        for project in projects:
            course = project.get("course")
            if course:
                courses[course["id"]] = (
                    f"{course['course_name']} · {course['semester']} · CRN {course['crn']}"
                )

        self.class_filter.blockSignals(True)
        while self.class_filter.count() > 2:
            self.class_filter.removeItem(2)
        for class_id, label in sorted(courses.items(), key=lambda entry: entry[1].casefold()):
            self.class_filter.addItem(label, class_id)
        self.class_filter.setCurrentIndex(max(0, self.class_filter.findData(selected_class)))
        self.class_filter.blockSignals(False)

        for project in projects:
            item = QListWidgetItem(project["name"], self.project_list)
            item.setData(Qt.ItemDataRole.UserRole, project)
            detail = [courses.get(project.get("class_id"), "Standalone")]
            if project.get("team_name"):
                detail.append(project["team_name"])
            if project.get("deadline"):
                detail.append(f"Due {project['deadline']}")
            description = project.get("description") or ""
            item.setToolTip(f"<p>{escape(description or project['name'])}</p>")
            item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, " · ".join(detail + [description]))
            self.project_list.setItemWidget(item, ProjectCard(
                project["name"], description, " · ".join(detail),
            ))
        self.resize_cards()
        self.filter_projects()

    def create_project(self):
        try:
            classes = self.api_client.get_classes()

        except (httpx.HTTPError, ValueError):
            QMessageBox.warning(
                self,
                "Classes Unavailable",
                "Could not retrieve classes. You can still create a standalone project."
            )

            classes = []

        dialog = CreateProjectDialog(self, classes=classes)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.api_client.create_project(**dialog.get_data())

            except httpx.HTTPError as error:
                QMessageBox.warning(
                    self,
                    "Save Failed",
                    f"Could not save project:\n{error}"
                )
                return

            self.load_projects()

    def open_current_project(self):
        item = self.project_list.currentItem()
        if item is not None and not item.isHidden():
            self.open_selected_project(item)

    def open_selected_project(self, item):
        project = item.data(Qt.ItemDataRole.UserRole)
        if project:
            self.project_opened.emit(project)
