"""Small, backend-independent widgets for assembling application pages."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QSizePolicy, QWidget

from desktop.ui import tokens


def set_style_property(widget: QWidget, name: str, value: str | bool) -> None:
    """Refresh Qt selectors after a dynamic state changes."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


def text_label(text: str = "", style: str = "") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if style:
        label.setProperty("uiText", style)
    return label


def button(text: str, variant: str = "secondary", **kwargs) -> QPushButton:
    control = QPushButton(text, **kwargs)
    control.setProperty("uiVariant", variant)
    return control


class Sidebar(QFrame):
    def __init__(self, product_name: str):
        super().__init__()
        from desktop.ui.layouts import vertical_layout

        self.setProperty("uiSurface", "sidebar")
        self.setMinimumWidth(tokens.SIDEBAR_WIDTH)
        self.setMaximumWidth(tokens.SIDEBAR_MAXIMUM)
        self.body = vertical_layout(self, margin=tokens.LG, spacing=tokens.XS)
        self.body.addWidget(text_label(product_name, "brand"))
        self.body.addSpacing(tokens.LG)


class PageHeader(QWidget):
    def __init__(self, title: str, description: str = "", *, level: str = "title"):
        super().__init__()
        from desktop.ui.layouts import vertical_layout

        layout = vertical_layout(self, margin=0, spacing=tokens.XS)
        self.title = text_label(title, level)
        layout.addWidget(self.title)
        if description:
            layout.addWidget(text_label(description, "muted"))


class Card(QFrame):
    def __init__(self, title: str = "", description: str = ""):
        super().__init__()
        from desktop.ui.layouts import vertical_layout

        self.setProperty("uiSurface", "card")
        self.body = vertical_layout(self, margin=tokens.LG, spacing=tokens.SM)
        if title:
            self.body.addWidget(text_label(title, "section"))
        if description:
            self.body.addWidget(text_label(description, "muted"))
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)


class FeedbackLabel(QLabel):
    def __init__(self, text: str = "", tone: str = "info"):
        super().__init__(text)
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setProperty("uiTone", tone)

    def set_feedback(self, text: str, tone: str) -> None:
        self.setText(text)
        set_style_property(self, "uiTone", tone)


class StatusBadge(FeedbackLabel):
    def __init__(self, text: str, tone: str = "info"):
        super().__init__(text, tone)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)


class ProjectCard(Card):
    def __init__(self, title: str, description: str, detail: str):
        super().__init__()
        self.body.addWidget(text_label(title, "section"))
        if detail:
            self.body.addWidget(text_label(detail, "small"))
        if description:
            preview = " ".join(description.split())
            if len(preview) > 120:
                preview = preview[:117].rstrip() + "…"
            self.body.addWidget(text_label(preview, "muted"))
        # The containing item view owns selection and keyboard focus.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
