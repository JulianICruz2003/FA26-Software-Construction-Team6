"""Run with python -m examples.component_gallery. No server is required."""

from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QHBoxLayout, QLineEdit,
    QProgressBar, QScrollArea, QTableWidget, QTableWidgetItem,
)

from desktop.ui import tokens
from desktop.ui.components import Card, FeedbackLabel, PageHeader, ProjectCard, StatusBadge, button, set_style_property
from desktop.ui.layouts import confirm_removal, form_layout, scroll_content, vertical_layout
from desktop.ui.theme import apply_theme

from examples.example_page import build_example


def build_gallery() -> QScrollArea:
    gallery = QScrollArea()
    gallery.setWindowTitle("Miner Project Hub · Component gallery")
    gallery.resize(850, 820)
    layout = vertical_layout(scroll_content(gallery))
    layout.addWidget(PageHeader("Component gallery", "Developer preview with demonstration data."))

    actions = Card("Buttons")
    row = QHBoxLayout()
    for label, variant in [
        ("Primary", "primary"), ("Secondary", "secondary"), ("Text", "text"),
        ("Destructive", "danger"), ("Disabled", "secondary"),
    ]:
        row.addWidget(button(label, variant, enabled=label != "Disabled"))
    actions.body.addLayout(row)
    layout.addWidget(actions)

    fields = Card("Form inputs")
    form = form_layout()
    name = QLineEdit()
    name.setPlaceholderText("Search demonstration projects")
    name.setClearButtonEnabled(True)
    form.addRow("&Search", name)
    invalid = QLineEdit("Missing university domain")
    set_style_property(invalid, "uiInvalid", True)
    form.addRow("&University email", invalid)
    form.addRow("", FeedbackLabel("Enter a university email address.", "error"))
    role = QComboBox()
    role.addItems(["Member", "Team Lead", "Reviewer"])
    form.addRow("&Project role", role)
    date = QDateEdit()
    date.setCalendarPopup(True)
    form.addRow("&Deadline", date)
    form.addRow(QCheckBox("Show completed tasks"))
    fields.body.addLayout(form)
    layout.addWidget(fields)

    information = Card("Status and progress")
    badges = QHBoxLayout()
    for text, tone in [("Complete", "success"), ("Pending", "warning"), ("Shared", "info"), ("Failed", "error")]:
        badges.addWidget(StatusBadge(text, tone))
    badges.addStretch()
    information.body.addLayout(badges)
    progress = QProgressBar()
    progress.setAccessibleName("Demonstration progress")
    progress.setValue(50)
    information.body.addWidget(progress)
    information.body.addWidget(FeedbackLabel("No projects match your search.", "info"))
    layout.addWidget(information)

    table_card = Card("Task table")
    table = QTableWidget(2, 2)
    table.setHorizontalHeaderLabels(["Task", "Status"])
    table.horizontalHeader().setStretchLastSection(True)
    table.setMinimumHeight(tokens.ROW * 3)
    table.setAlternatingRowColors(True)
    for index, (title, status) in enumerate([("Plan field tests", "Complete"), ("Review notes", "Pending")]):
        table.setItem(index, 0, QTableWidgetItem(title))
        table.setItem(index, 1, QTableWidgetItem(status))
    table_card.body.addWidget(table)
    layout.addWidget(table_card)

    preview = button("Open Confirmation", "secondary")
    preview.clicked.connect(lambda: confirm_removal(gallery, "This dialog uses demonstration data."))
    layout.addWidget(ProjectCard("Robotics Lab", "Prepare the rover for field testing.", "Desert Robotics"))
    layout.addWidget(preview)
    layout.addWidget(build_example())
    return gallery


if __name__ == "__main__":
    app = QApplication([])
    apply_theme(app)
    window = build_gallery()
    window.show()
    app.exec()
