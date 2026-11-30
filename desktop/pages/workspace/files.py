
from pathlib import Path

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)


from desktop.ui import tokens
from desktop.ui.components import PageHeader, button, text_label
from desktop.ui.layouts import vertical_layout


class FilesTab(QWidget):
    def __init__(self):
        super().__init__()

        layout = vertical_layout(self, margin=tokens.LG, spacing=tokens.MD)

        layout.addWidget(PageHeader("Project Files", level="section"))
        self.project_label = text_label("No project selected", "muted")
        layout.addWidget(self.project_label)

        # File controls
        toolbar = QHBoxLayout()

        self.add_button = button("Add Files", "primary")
        self.remove_button = button("Remove Selected", "danger")

        toolbar.addWidget(self.add_button)
        toolbar.addWidget(self.remove_button)
        toolbar.addStretch()

        layout.addLayout(toolbar)

        # File table
        self.file_table = QTableWidget()
        self.file_table.setAccessibleName("Project Files")
        self.file_table.setAlternatingRowColors(True)
        self.file_table.setShowGrid(False)
        self.file_table.verticalHeader().setVisible(False)
        self.file_table.verticalHeader().setDefaultSectionSize(tokens.ROW)
        self.file_table.setColumnCount(3)

        self.file_table.setHorizontalHeaderLabels([
            "File Name",
            "Type",
            "Size"
        ])

        self.file_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        self.file_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.file_table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )

        self.file_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        layout.addWidget(self.file_table)

        # File count
        self.file_count = text_label("Files stay on this device.", "muted")
        layout.addWidget(self.file_count)

        # Track selected file paths
        self.selected_paths = set()

        # Connect buttons
        self.add_button.clicked.connect(self.add_files)
        self.remove_button.clicked.connect(self.remove_files)

    def add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Files",
            "",
            "All Files (*)"
        )

        for file_path in paths:
            if file_path in self.selected_paths:
                continue

            path = Path(file_path)

            try:
                size_bytes = path.stat().st_size
            except OSError:
                continue

            row = self.file_table.rowCount()
            self.file_table.insertRow(row)

            name_item = QTableWidgetItem(path.name)
            name_item.setData(Qt.ItemDataRole.UserRole, file_path)

            file_type = path.suffix or "File"
            size = f"{size_bytes / 1024:.1f} KB"

            self.file_table.setItem(row, 0, name_item)
            self.file_table.setItem(
                row, 1, QTableWidgetItem(file_type)
            )
            self.file_table.setItem(
                row, 2, QTableWidgetItem(size)
            )

            self.selected_paths.add(file_path)

        self.update_file_count()

    def remove_files(self):
        rows = sorted(
            {index.row() for index in
             self.file_table.selectedIndexes()},
            reverse=True
        )

        for row in rows:
            item = self.file_table.item(row, 0)
            self.selected_paths.discard(item.data(Qt.ItemDataRole.UserRole))
            self.file_table.removeRow(row)

        self.update_file_count()

    def update_file_count(self):
        count = self.file_table.rowCount()
        self.file_count.setText(
            f"{count} local files selected · Files stay on this device."
        )

    def set_project(self, project):
        self.project_label.setText(
            f"Files for: {project['name']}"
        )

        # Clear local selections for the new project
        self.file_table.setRowCount(0)
        self.selected_paths.clear()
        self.update_file_count()
