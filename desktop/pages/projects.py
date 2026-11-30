import httpx

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QWidget

from desktop.dialogs.create_project import CreateProjectDialog
from desktop.ui import tokens
from desktop.ui.components import FeedbackLabel, PageHeader, ProjectCard, button, set_style_property
from desktop.ui.layouts import vertical_layout


class ProjectsPage(QWidget):
    project_opened = Signal(dict)

    def __init__(self, api_client, *, load_on_init=True):
        super().__init__()
        self.api_client = api_client
        self.has_loaded = False
        self.load_failed = False
        layout = vertical_layout(self)
        layout.addWidget(PageHeader("Shared Projects", "Browse projects shared across accounts or create a standalone project."))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(tokens.SM)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search projects…")
        self.search.setAccessibleName("Search projects")
        self.search.setClearButtonEnabled(True)
        self.create_button = button("New Project", "primary")
        self.refresh_button = button("Refresh")
        self.refresh_button.clicked.connect(self.load_projects)
        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(self.create_button)
        layout.addLayout(toolbar)

        self.load_status = FeedbackLabel("Project list has not loaded yet.")
        layout.addWidget(self.load_status)
        self.project_list = QListWidget()
        self.project_list.setProperty("uiSurface", "projects")
        self.project_list.setSpacing(tokens.XS)
        self.project_list.setAccessibleName("Shared projects")
        layout.addWidget(self.project_list, 1)

        self.search.textChanged.connect(self.filter_projects)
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

    def filter_projects(self, text):
        matches = 0
        for row in range(self.project_list.count()):
            item = self.project_list.item(row)
            visible = text.casefold() in item.text().casefold()
            item.setHidden(not visible)
            matches += visible
        if self.has_loaded and not self.load_failed:
            message = "No projects match your search." if self.project_list.count() else "No shared projects yet."
            self.load_status.set_feedback(message, "info")
            self.load_status.setVisible(not matches)

    def load_projects(self):
        try:
            projects = self.api_client.get_projects()
        except (httpx.HTTPError, ValueError):
            self.load_failed = True
            self.load_status.set_feedback("Could not load shared projects. Select Refresh to retry.", "error")
            self.load_status.show()
            return

        self.has_loaded = True
        self.load_failed = False
        self.project_list.clear()
        for project in projects:
            item = QListWidgetItem(project["name"], self.project_list)
            item.setData(Qt.ItemDataRole.UserRole, project)
            self.project_list.setItemWidget(item, ProjectCard(
                project["name"], project.get("description") or "", project.get("team_name") or "",
            ))
        self.resize_cards()
        self.filter_projects(self.search.text())

    def create_project(self):
        try:
            classes = self.api_client.get_classes()

        except httpx.HTTPError:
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
