"""Initialize the same visual language for windows, dialogs and developer tools."""

from pathlib import Path
from string import Template

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from desktop.ui.tokens import BODY, COLORS, STYLE_VALUES


def apply_theme(app: QApplication) -> None:
    font = QFont(app.font())
    font.setPixelSize(BODY)
    app.setFont(font)
    palette = app.palette()
    for role, color in {
        QPalette.ColorRole.Window: "canvas",
        QPalette.ColorRole.Base: "surface",
        QPalette.ColorRole.AlternateBase: "canvas",
        QPalette.ColorRole.Text: "text",
        QPalette.ColorRole.WindowText: "text",
        QPalette.ColorRole.Button: "surface",
        QPalette.ColorRole.ButtonText: "text",
        QPalette.ColorRole.Highlight: "info_bg",
        QPalette.ColorRole.HighlightedText: "navy",
        QPalette.ColorRole.PlaceholderText: "muted",
    }.items():
        palette.setColor(role, QColor(COLORS[color]))
    app.setPalette(palette)
    template = Path(__file__).with_name("styles.qss").read_text(encoding="utf-8")
    app.setStyleSheet(Template(template).substitute(STYLE_VALUES))
