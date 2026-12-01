"""Progress widgets shared by dashboards and their detailed task views."""

import httpx
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QLineEdit, QProgressBar

from desktop.pages.dashboard import FeaturePage
from desktop.pages.projects import projects_for_classes
from desktop.task_progress import class_records, deadline_entries, load_task_entries, project_records, summarize
from desktop.task_status import STATUS_TONES, TASK_STATUSES
from desktop.ui.components import Card, FeedbackLabel, StatusBadge, button, set_style_property, text_label
from desktop.ui.layouts import form_layout


def task_load_error(error, *, dashboard=False):
    if isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 401:
        return "Session expired. Sign in again."
    retry = "Select Refresh Dashboard" if dashboard else "Select Refresh"
    return f"Task progress unavailable. {retry} to retry."


def clear_widgets(layout, *, keep=0):
    while layout.count() > keep:
        widget = layout.takeAt(keep).widget()
        widget.hide()
        widget.setParent(None)
        widget.deleteLater()


def add_progress(card, progress, *, noun="tasks"):
    if not progress.total:
        card.body.addWidget(FeedbackLabel(f"No {noun} yet."))
        return
    text = f"{progress.completed} of {progress.total} {noun} complete ({progress.percentage}%)"
    card.body.addWidget(text_label(text))
    bar = QProgressBar()
    bar.setAccessibleName(text)
    bar.setRange(0, progress.total)
    bar.setValue(progress.completed)
    bar.setTextVisible(False)
    set_style_property(bar, "uiProgress", "complete" if progress.completed == progress.total else "incomplete")
    card.body.addWidget(bar)


def add_totals(card, entries, *, personal, project_count):
    progress = summarize(entries)
    add_progress(card, progress, noun="assigned tasks" if personal else "tasks")
    card.body.addWidget(text_label(
        f"To Do: {progress.to_do} · In Progress: {progress.in_progress} · Completed: {progress.completed}",
        "muted",
    ))
    if not personal:
        card.body.addWidget(text_label(f"Projects: {project_count}", "muted"))
    upcoming, overdue = deadline_entries(entries)
    card.body.addWidget(FeedbackLabel(f"Upcoming task deadlines: {len(upcoming)}"))
    card.body.addWidget(FeedbackLabel(f"Overdue tasks: {len(overdue)}", "warning" if overdue else "info"))
    return upcoming, overdue


def project_metadata(project):
    course = project.get("course") or {}
    return " · ".join(filter(None, (course.get("course_name"), project.get("team_name"))))


def add_project_progress(card, project, entries, open_project, *, show_deadline=False):
    panel = Card(project["name"])
    metadata = project_metadata(project)
    if metadata:
        panel.body.addWidget(text_label(metadata, "muted"))
    if show_deadline and project.get("deadline"):
        panel.body.addWidget(text_label(f"Project deadline: {project['deadline']}", "muted"))
    add_progress(panel, summarize(entries))
    control = button("Open Project", "text")
    control.setAccessibleName(f"Open project {project['name']}")
    control.clicked.connect(lambda: open_project(project))
    panel.body.addWidget(control, alignment=Qt.AlignmentFlag.AlignLeft)
    card.body.addWidget(panel)


def add_task(card, entry, open_tasks, *, personal):
    panel = Card(entry.task["title"])
    course = entry.project.get("course") or {}
    detail = [entry.project["name"], course.get("course_name")]
    if not personal:
        assignee = entry.task.get("assignee_name")
        detail.append(assignee or ("Assignee name unavailable" if entry.task.get("assignee_id") else "Unassigned"))
    panel.body.addWidget(text_label(" · ".join(filter(None, detail)), "muted"))
    when = str(entry.due_date) if entry.due_date else "No deadline"
    if entry.deadline not in ("No Deadline", "Completed"):
        when = f"{when} · {entry.deadline}"
    panel.body.addWidget(FeedbackLabel(when, "warning" if entry.deadline == "Overdue" else "info"))
    panel.body.addWidget(StatusBadge(entry.status, STATUS_TONES[entry.status]))
    control = button("Open Project Tasks", "text")
    control.setAccessibleName(f"Open tasks for {entry.task['title']} in {entry.project['name']}")
    control.clicked.connect(lambda: open_tasks(entry.project))
    panel.body.addWidget(control, alignment=Qt.AlignmentFlag.AlignLeft)
    card.body.addWidget(panel)


def refresh_dashboard_tasks(card, api, projects, open_tasks, *, personal=False, student_id=None,
                            open_project=None):
    clear_widgets(card.body, keep=1)
    try:
        if projects is None:
            raise ValueError("Project list unavailable")
        entries = load_task_entries(api, projects, personal=personal, student_id=student_id)
    except (httpx.HTTPError, ValueError) as error:
        card.body.addWidget(FeedbackLabel(task_load_error(error, dashboard=True), "error"))
        return

    upcoming, overdue = add_totals(card, entries, personal=personal, project_count=len(projects))
    if open_project is not None:
        for project in projects[:3]:
            add_project_progress(
                card, project, [entry for entry in entries if entry.project["id"] == project["id"]],
                open_project,
            )
    for title, items in (("Upcoming Task Deadlines", upcoming), ("Overdue Tasks", overdue)):
        if items:
            preview = Card(title)
            card.body.addWidget(preview)
            for entry in items[:2]:
                add_task(preview, entry, open_tasks, personal=personal)


class TaskProgressPage(FeaturePage):
    """Personal task browser or taught-class progress, using the same read-only data."""

    project_opened = Signal(dict)
    tasks_opened = Signal(dict)

    def __init__(self, api, *, personal=False, student_id=None):
        super().__init__(
            "My Tasks" if personal else "Reviews / Progress",
            "Filter your assigned tasks. The summary covers all your projects." if personal
            else "Task progress and deadlines for projects in the classes you teach.",
            scrollable=True,
        )
        self.api = api
        self.personal = personal
        self.student_id = student_id
        self.projects = []
        self.entries = []
        self.ready = False
        self.add_action("Refresh", self.refresh)
        self.feedback = FeedbackLabel()
        self.layout_box.insertWidget(3, self.feedback)
        filters = form_layout()
        self.layout_box.insertLayout(4, filters)
        if not personal:
            self.class_filter = self.add_filter(filters, "&Class", "All classes", on_change=self.change_class)
        self.project_filter = self.add_filter(filters, "&Project", "All projects")
        if personal:
            self.status_filter = self.add_filter(filters, "&Status", "All statuses", TASK_STATUSES)
            self.deadline_filter = self.add_filter(
                filters, "&Deadline", "All deadlines", ("Overdue", "Due Today", "Upcoming", "No Deadline"),
            )
            self.search = QLineEdit()
            self.search.setClearButtonEnabled(True)
            self.search.setPlaceholderText("Search by task or project name")
            filters.addRow("S&earch", self.search)
            self.search.textChanged.connect(self.render)

        self.summary = Card("Personal Task Progress" if personal else "Overall Class Project Progress")
        self.results = Card("Assigned Tasks" if personal else "Project Progress and Deadlines")
        self.layout_box.insertWidget(5, self.summary)
        self.layout_box.insertWidget(6, self.results)

    def add_filter(self, form, label, all_text, options=(), *, on_change=None):
        control = QComboBox()
        control.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        control.setMinimumContentsLength(16)
        control.addItem(all_text)
        for option in options:
            control.addItem(option, option)
        form.addRow(label, control)
        control.currentIndexChanged.connect(on_change or self.render)
        return control

    @staticmethod
    def fill_filter(control, items):
        current = control.currentData()
        control.blockSignals(True)
        while control.count() > 1:
            control.removeItem(1)
        for name, record_id in items:
            control.addItem(name, record_id)
        control.setCurrentIndex(max(0, control.findData(current)))
        control.blockSignals(False)

    def change_class(self):
        class_id = self.class_filter.currentData()
        self.fill_filter(self.project_filter, (
            (project["name"], project["id"]) for project in self.projects
            if class_id is None or project.get("class_id") == class_id
        ))
        self.render()

    def refresh(self):
        self.ready = False
        self.projects = []
        self.entries = []
        self.feedback.show()
        self.feedback.set_feedback("Loading task progress…", "info")
        self.summary.hide()
        self.results.hide()
        clear_widgets(self.summary.body, keep=1)
        clear_widgets(self.results.body, keep=1)

        try:
            classes = [] if self.personal else class_records(self.api.get_classes())
            projects = (
                project_records(self.api.get_projects()) if self.personal
                else project_records(projects_for_classes(self.api, classes))
            )
            entries = load_task_entries(self.api, projects, personal=self.personal, student_id=self.student_id)
        except (httpx.HTTPError, ValueError) as error:
            self.fill_filter(self.project_filter, ())
            if not self.personal:
                self.fill_filter(self.class_filter, ())
            self.feedback.set_feedback(task_load_error(error), "error")
            return

        self.projects = projects
        self.entries = entries
        self.ready = True
        self.feedback.hide()
        self.summary.show()
        self.results.show()
        if self.personal:
            self.fill_filter(self.project_filter, ((p["name"], p["id"]) for p in projects))
            self.render()
        else:
            self.fill_filter(self.class_filter, ((course["course_name"], course["id"]) for course in classes))
            self.change_class()

    def render(self):
        if not self.ready:
            return
        clear_widgets(self.summary.body, keep=1)
        clear_widgets(self.results.body, keep=1)
        project_id = self.project_filter.currentData()
        class_id = None if self.personal else self.class_filter.currentData()
        projects = [
            project for project in self.projects
            if (project_id is None or project["id"] == project_id)
            and (class_id is None or project.get("class_id") == class_id)
        ]
        project_ids = {project["id"] for project in projects}
        entries = [entry for entry in self.entries if entry.project["id"] in project_ids]
        if self.personal:
            self.render_personal(entries)
            return
        upcoming, overdue = add_totals(self.summary, entries, personal=False, project_count=len(projects))
        if not projects:
            self.results.body.addWidget(FeedbackLabel("No associated projects in this scope."))
        for project in projects:
            add_project_progress(
                self.results, project, [entry for entry in entries if entry.project["id"] == project["id"]],
                self.project_opened.emit, show_deadline=True,
            )
        for title, items in (("Upcoming Task Deadlines", upcoming), ("Overdue Tasks", overdue)):
            panel = Card(title)
            self.results.body.addWidget(panel)
            if not items:
                panel.body.addWidget(FeedbackLabel("None in this scope."))
            for entry in items:
                add_task(panel, entry, self.tasks_opened.emit, personal=False)

    def render_personal(self, entries):
        add_totals(self.summary, self.entries, personal=True, project_count=len(self.projects))
        status = self.status_filter.currentData()
        deadline = self.deadline_filter.currentData()
        query = self.search.text().strip().casefold()
        matches = [
            entry for entry in entries
            if (status is None or entry.status == status)
            and (deadline is None or entry.deadline == deadline
                 or (deadline == "Upcoming" and entry.deadline == "Due Today"))
            and (query in entry.task["title"].casefold() or query in entry.project["name"].casefold())
        ]
        if deadline in ("Upcoming", "Due Today", "Overdue"):
            upcoming, overdue = deadline_entries(matches)
            matches = overdue if deadline == "Overdue" else upcoming
        if not matches:
            text = "No tasks match your filters." if self.entries else "You have no assigned tasks yet."
            self.results.body.addWidget(FeedbackLabel(text))
        for entry in matches:
            add_task(self.results, entry, self.tasks_opened.emit, personal=True)
