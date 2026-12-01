from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QScrollArea

from desktop.ui import tokens
from desktop.ui.components import Card, set_style_property, text_label
from desktop.ui.layouts import scroll_content, vertical_layout


class OverviewTab(QScrollArea):
    def __init__(self):
        super().__init__()
        layout = vertical_layout(scroll_content(self), margin=tokens.LG)

        description_card = Card("Description")
        self.description = text_label("No project selected.", "muted")
        description_card.body.addWidget(self.description)
        layout.addWidget(description_card)

        metadata = QHBoxLayout()
        metadata.setSpacing(tokens.MD)
        deadline = Card("Deadline")
        self.deadline_label = text_label("Not configured")
        deadline.body.addWidget(self.deadline_label)
        metadata.addWidget(deadline, 1)

        team = Card("Team name")
        self.team_name_label = text_label("Not configured")
        team.body.addWidget(self.team_name_label)
        metadata.addWidget(team, 1)
        layout.addLayout(metadata)

        tasks = Card("Task progress")
        self.task_status = text_label("Open a project to view its tasks.", "muted")
        self.progress = QProgressBar()
        self.progress.setAccessibleName("Project task progress")
        self.progress.setTextVisible(False)
        self.progress.hide()
        tasks.body.addWidget(self.task_status)
        tasks.body.addWidget(self.progress)
        layout.addWidget(tasks)
        layout.addStretch()

    def set_project(self, project):
        self.description.setText(project.get("description") or "No description provided.")
        self.deadline_label.setText(project.get("deadline") or "Not configured")
        self.team_name_label.setText(project.get("team_name") or "Not configured")

    def set_task_progress(self, complete: int, total: int) -> None:
        if total > 0:
            percentage = round(complete * 100 / total)
            self.task_status.setText(
                f"{complete} of {total} tasks complete ({percentage}%)"
            )
            self.progress.setRange(0, total)
            self.progress.setValue(complete)
            set_style_property(
                self.progress,
                "uiProgress",
                "complete" if complete == total else "incomplete",
            )
        elif total == 0:
            self.task_status.setText("No tasks yet.")
            set_style_property(self.progress, "uiProgress", "incomplete")
        else:
            self.task_status.setText("Task progress unavailable. See Tasks for details.")
            set_style_property(self.progress, "uiProgress", "incomplete")
        self.progress.setVisible(total > 0)
