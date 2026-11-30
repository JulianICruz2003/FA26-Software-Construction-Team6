"""Run with python -m examples.example_page."""

from PySide6.QtWidgets import QApplication, QLineEdit, QWidget

from desktop.ui.components import Card, PageHeader, StatusBadge, button
from desktop.ui.layouts import form_layout, vertical_layout
from desktop.ui.theme import apply_theme


def build_example() -> QWidget:
    page = QWidget()
    page.setWindowTitle("Miner Project Hub · Example page")
    layout = vertical_layout(page)
    layout.addWidget(PageHeader("Project preferences", "A local example with demonstration data."))

    panel = Card("Display name")
    form = form_layout()
    name = QLineEdit("Robotics Lab")
    form.addRow("&Project name", name)
    panel.body.addLayout(form)

    status = StatusBadge("Ready")
    save = button("Apply Preview", "primary")
    save.clicked.connect(lambda: status.set_feedback(
        f"Preview updated to {name.text().strip()}" if name.text().strip() else "Enter a project name.",
        "success" if name.text().strip() else "error",
    ))
    panel.body.addWidget(save)
    panel.body.addWidget(status)
    layout.addWidget(panel)
    layout.addStretch()
    return page


if __name__ == "__main__":
    app = QApplication([])
    apply_theme(app)
    page = build_example()
    page.show()
    app.exec()
