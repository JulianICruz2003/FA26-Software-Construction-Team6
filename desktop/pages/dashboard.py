"""Shared presentation for the Student and Professor dashboards."""

import httpx

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QScrollArea, QSizePolicy, QWidget

from desktop.ui import tokens
from desktop.ui.components import Card, FeedbackLabel, PageHeader, button, text_label
from desktop.ui.layouts import scroll_content, vertical_layout


class DashboardPage(QScrollArea):
    action_requested = Signal(str)
    project_opened = Signal(dict)
    tasks_opened = Signal(dict)

    def __init__(self, title, name, introduction, summaries, actions, sections):
        super().__init__()
        content = scroll_content(self)
        layout = vertical_layout(content)
        heading = PageHeader(title, f"Welcome, {name}")
        self.title = heading.title
        layout.addWidget(heading)

        actions_card = Card("Quick actions", introduction)
        actions_grid = QGridLayout()
        actions_grid.setSpacing(tokens.SM)
        self.quick_actions = {}
        for index, (label, destination) in enumerate(actions):
            control = button(label, "primary" if index == 0 else "secondary")
            control.clicked.connect(
                lambda checked=False, page=destination: self.action_requested.emit(page)
            )
            self.quick_actions[label] = control
            actions_grid.addWidget(control, index // 2, index % 2)
        actions_grid.setColumnStretch(0, 1)
        actions_grid.setColumnStretch(1, 1)
        actions_card.body.addLayout(actions_grid)
        layout.addWidget(actions_card)

        if summaries:
            roadmap = Card("Workspace availability")
            for label, availability in summaries:
                roadmap.body.addWidget(text_label(f"{label} · {availability}", "muted"))
            layout.addWidget(roadmap)
        for section, description in sections:
            layout.addWidget(Card(section, description))
        layout.addStretch()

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
        return records

    def add_project_preview(self, card, project):
        name = project["name"]
        preview = name if len(name) <= 45 else f"{name[:42].rstrip()}…"
        control = button(f"Open {preview.replace('&', '&&')}", "text")
        control.setAccessibleName(f"Open {name}")
        control.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        control.clicked.connect(lambda: self.project_opened.emit(project))
        card.body.addWidget(control, alignment=Qt.AlignmentFlag.AlignLeft)


class FeaturePage(QWidget):
    def __init__(self, title, description, *, scrollable=False):
        super().__init__()
        content = self
        if scrollable:
            area = QScrollArea()
            content = scroll_content(area)
            vertical_layout(self, margin=0, spacing=0).addWidget(area)
        self.layout_box = vertical_layout(content)
        header = PageHeader(title)
        self.title = header.title
        self.status = text_label(description, "muted")
        self.layout_box.addWidget(header)
        self.layout_box.addWidget(self.status)
        self.layout_box.addStretch()

    def add_action(self, label, callback):
        control = button(label, "primary")
        control.clicked.connect(callback)
        self.layout_box.insertWidget(
            self.layout_box.count() - 1, control, alignment=Qt.AlignmentFlag.AlignLeft
        )
