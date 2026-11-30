# Desktop GUI design system

Miner Project Hub is a PySide6 desktop client. Each page composes standard Qt controls and shared presentation widgets. `desktop/main.py` applies one theme before the first dialog opens.

| Location | Responsibility |
| --- | --- |
| `desktop/ui/tokens.py` | Semantic colors, typography sizes, borders, radii, and dimensions |
| `desktop/ui/theme.py`, `styles.qss` | Application palette, platform font, and token-based Qt selectors |
| `desktop/ui/layouts.py` | Shared page, scroll, form, and dialog layout functions |
| `desktop/ui/components.py` | Page headers, cards, project cards, buttons, badges, and inline feedback |
| `desktop/ui/icons.py` | Locally drawn, scalable sidebar icons |
| `desktop/app_window.py` | Role-based navigation and current project state |
| `desktop/pages/`, `desktop/dialogs/` | Feature-specific display, validation, signals, and user actions |
| `desktop/services/api_client.py` | HTTP requests and client session handling |
| `shared/`, `server/` | Shared validation and backend data and business rules |

## Visual conventions

Use navy `#041E42` for the sidebar, primary actions, and headings. Orange `#FF8200` highlights selected items and progress. White surfaces sit on a `#F5F7FA` canvas. Use the success, warning, error, and information foreground and background pairs from `tokens.COLORS`. Describe the meaning in text as well. The platform application font uses the shared body size. Headers and supporting labels use the central type scale.

The spacing scale is `XS`, `SM`, `MD`, `LG`, `XL`, `XXL`, and `XXXL`, representing 4, 8, 12, 16, 24, 32, and 48 Qt logical pixels. Use layout margins and size policies. Give long strings wrapping and space to grow. Wrap long pages in a resizable scroll area and let tables use their own scrollbars. Check layouts at minimum window size and with Qt scale factors above one.

## Create a page

```python
from PySide6.QtWidgets import QLineEdit, QWidget

from desktop.ui.components import Card, PageHeader, StatusBadge, button
from desktop.ui.layouts import form_layout, vertical_layout

page = QWidget()
layout = vertical_layout(page)
layout.addWidget(PageHeader("Project preferences", "Choose a display name."))

panel = Card("Display name")
form = form_layout()
name = QLineEdit()
form.addRow("&Name", name)
panel.body.addLayout(form)

status = StatusBadge("Ready")
save = button("Apply Preview", "primary")
save.clicked.connect(lambda: status.set_feedback("Preview applied", "success"))
panel.body.addWidget(save)
panel.body.addWidget(status)
layout.addWidget(panel)
layout.addStretch()
```

Register a production page and its route in `MainWindow` when the feature can be used by the intended role. Keep project actions in the page or workspace and use signals to request navigation. See `examples/example_page.py` for a runnable version.

Use `button(text, variant)` with `primary`, `secondary`, `text`, or `danger`. The shell uses `nav` for its checkable items. Use `FeedbackLabel.set_feedback(message, tone)` for loading, empty, error, or success messages and `StatusBadge` for compact status text. Use a standard `QProgressBar` with a real total and provide readable text for its value. The shared theme styles native text fields, password fields, date editors, dropdowns, lists, tables, and tabs.

## Create a dialog

```python
from PySide6.QtWidgets import QDialog, QLineEdit
from desktop.ui.layouts import dialog_buttons, dialog_form

dialog = QDialog(parent)
layout, form = dialog_form(dialog, "Rename Project", "Set the new display name.")
name = QLineEdit()
form.addRow("&Name", name)
actions = dialog_buttons()
actions.accepted.connect(dialog.accept)  # Validate first when the form requires it.
actions.rejected.connect(dialog.reject)
layout.addWidget(actions)
```

Use `confirm_removal(parent, message)` for destructive confirmations and keep cancellation easy with Escape. Use a normal form label with a keyboard mnemonic or give unlabeled controls an accessible name. Preserve tab order, default-button behavior, and visible focus. Prefer clear feedback near the control and keep error messages free of private input.

## Extend the system

1. Check whether Qt or an existing component already provides the behavior. Add a shared class when it removes repeated composition or behavior.
2. Keep component constructors based on display values and standard Qt signals. Put API calls in the service and feature orchestration in the caller.
3. Add shared values to `tokens.py` and reference them from `styles.qss`. Use narrowly scoped widget properties and `set_style_property` for dynamic variants. Handle default, hover, focus, pressed, selected, disabled, and error states as applicable.
4. Use Qt standard icons or properly licensed local assets. For an icon-only action set an accessible name and a tooltip. Update bundler resource entries when adding local assets.
5. Document the import and usage, add a gallery example when appropriate, and verify the state changes with the relevant Qt tests.

Avoid inline QSS, fixed widget geometry, placeholder labels as the only input instructions, color-only status, and duplicated wrappers around standard Qt controls.

## Run and verify

From the repository root with development requirements installed:

```bash
python -m examples.component_gallery
python -m examples.example_page
QT_QPA_PLATFORM=offscreen python -m pytest -q
QT_QPA_PLATFORM=offscreen RUN_POSTGRES_TESTS=1 python -m pytest -q
```

The gallery and example use demonstration data and run without FastAPI or PostgreSQL. Use the gallery to inspect validation, focus and action states, and the form and dialog layouts.

For native verification, follow the [README setup](../README.md#run-locally-macos-linux-or-windows) on macOS or Windows and run `python -m desktop.main`. Run `python -m pytest -q` from the same environment. With Docker running, set `RUN_POSTGRES_TESTS=1` in the shell or `$env:RUN_POSTGRES_TESTS = '1'` in PowerShell to run database tests. Exercise login and registration, both dashboard roles, project and tab switching, task completion, Team actions, the native file picker, and sign-out. Check the minimum window size and operating system display scaling settings.

Build on the target operating system using the README PyInstaller command. Start the bundle from outside the repository and confirm that the themed sign-in dialog appears. The sidebar icons are drawn with Qt. The QSS must be bundled as data under `desktop/ui`.
