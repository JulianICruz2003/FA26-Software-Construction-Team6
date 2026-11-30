"""Shared presentation for the Student and Professor dashboards."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QScrollArea, QWidget

from desktop.ui import tokens
from desktop.ui.components import Card, PageHeader, button, text_label
from desktop.ui.layouts import scroll_content, vertical_layout


class DashboardPage(QScrollArea):
    action_requested = Signal(str)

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

        roadmap = Card("Workspace availability")
        for label, availability in summaries:
            roadmap.body.addWidget(text_label(f"{label} · {availability}", "muted"))
        layout.addWidget(roadmap)
        for section, description in sections:
            layout.addWidget(Card(section, description))
        layout.addStretch()


class FeaturePage(QWidget):
    def __init__(self, title, description):
        super().__init__()
        self.layout_box = vertical_layout(self)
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
