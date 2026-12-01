"""Shared page geometry, scrolling and dialog form conventions."""

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QScrollArea, QVBoxLayout, QWidget

from desktop.ui import tokens


def vertical_layout(parent: QWidget, *, margin: int = tokens.XL, spacing: int = tokens.LG) -> QVBoxLayout:
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return layout


def scroll_content(area: QScrollArea) -> QWidget:
    content = QWidget()
    area.setProperty("uiSurface", "canvas")
    area.setWidgetResizable(True)
    area.setWidget(content)
    return content


def form_layout() -> QFormLayout:
    form = QFormLayout()
    form.setSpacing(tokens.MD)
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    return form


def dialog_form(dialog: QDialog, title: str, description: str = "") -> tuple[QVBoxLayout, QFormLayout]:
    from desktop.ui.components import PageHeader

    dialog.setWindowTitle(title)
    dialog.resize(tokens.DIALOG_WIDTH, dialog.height())
    layout = vertical_layout(dialog)
    layout.addWidget(PageHeader(title, description))
    form = form_layout()
    layout.addLayout(form, 1)
    return layout, form


def dialog_buttons(*, destructive: bool = False) -> QDialogButtonBox:
    accept = QDialogButtonBox.StandardButton.Yes if destructive else QDialogButtonBox.StandardButton.Save
    box = QDialogButtonBox(accept | QDialogButtonBox.StandardButton.Cancel)
    box.button(accept).setProperty("uiVariant", "danger" if destructive else "primary")
    return box


def confirm_removal(
    parent: QWidget, message: str, *, title: str = "Confirm removal", action: str = "Remove"
) -> bool:
    from desktop.ui.components import PageHeader

    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(tokens.DIALOG_WIDTH)
    layout = vertical_layout(dialog)
    layout.addWidget(PageHeader(title, message))
    actions = dialog_buttons(destructive=True)
    remove = actions.button(QDialogButtonBox.StandardButton.Yes)
    remove.setText(action)
    remove.setAutoDefault(False)
    cancel = actions.button(QDialogButtonBox.StandardButton.Cancel)
    actions.accepted.connect(dialog.accept)
    actions.rejected.connect(dialog.reject)
    layout.addWidget(actions)
    cancel.setDefault(True)
    cancel.setFocus()
    return dialog.exec() == QDialog.DialogCode.Accepted
