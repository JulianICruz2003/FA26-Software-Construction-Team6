import httpx

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QLineEdit,
    QAbstractItemView
)

from desktop.pages.dashboard import FeaturePage
from desktop.ui.components import text_label
from desktop.ui.layouts import form_layout


ENROLLMENT_CODE_ROLE = Qt.ItemDataRole.UserRole + 1


class RosterRequestSignals(QObject):
    finished = Signal(int, object)


class RosterRequest(QRunnable):
    def __init__(self, fetch_roster, class_id):
        super().__init__()
        self.fetch_roster = fetch_roster
        self.class_id = class_id
        self.signals = RosterRequestSignals()

    def run(self):
        try:
            students = self.fetch_roster(self.class_id)
        except (httpx.HTTPError, ValueError):
            students = None
        self.signals.finished.emit(self.class_id, students)


class MyClassesPage(FeaturePage):

    def __init__(self, api_client):
        super().__init__(
            "My Classes",
            "View and manage the courses you teach."
        )

        self.api_client = api_client

        # Classes table
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setAccessibleName("Classes taught")

        self.table.setHorizontalHeaderLabels([
            "Course Name",
            "CRN",
            "Semester"
        ])

        # Prevent direct editing
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        # Select an entire class row
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        # Table appearance
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )

        # Add the table to the page
        self.layout_box.insertWidget(2, self.table, 1)
        self.layout_box.setStretch(
            self.layout_box.count() - 1, 0
        )

        self.enrollment_code = QLineEdit()
        self.enrollment_code.setReadOnly(True)
        self.enrollment_code.setPlaceholderText("Select a class to view its code")
        code_form = form_layout()
        code_form.addRow("&Enrollment code", self.enrollment_code)
        self.layout_box.insertLayout(self.layout_box.count() - 1, code_form)

        # Student roster heading
        self.roster_heading = text_label("Student Roster", "section")

        self.roster_status = text_label(
            "Select a class to view its roster.",
            "muted"
        )

        # Student roster table
        self.roster_table = QTableWidget()

        self.roster_table.setColumnCount(2)
        self.roster_table.setAccessibleName("Student roster")

        self.roster_table.setHorizontalHeaderLabels([
            "Student Name",
            "Email"
        ])

        self.roster_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.roster_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.roster_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.roster_table.verticalHeader().setVisible(False)
        self.roster_table.setAlternatingRowColors(True)

        self.roster_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        # Add roster components before the final layout stretch
        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.roster_heading
        )

        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.roster_status
        )

        self.layout_box.insertWidget(
            self.layout_box.count() - 1,
            self.roster_table,
            1
        )

        # Connect class selection to roster retrieval
        self.roster_request_pending = False
        self.roster_timer = QTimer(self)
        self.roster_timer.setInterval(5000)
        self.roster_timer.timeout.connect(self.load_roster)
        self.table.itemSelectionChanged.connect(self.show_selected_class)

    def showEvent(self, event):
        super().showEvent(event)
        self.load_roster()
        self.update_roster_timer()

    def hideEvent(self, event):
        self.roster_timer.stop()
        super().hideEvent(event)

    def update_roster_timer(self):
        if self.isVisible() and self.table.selectionModel().hasSelection():
            self.roster_timer.start()
        else:
            self.roster_timer.stop()

    def selected_class(self):
        rows = self.table.selectionModel().selectedRows()
        return self.table.item(rows[0].row(), 0) if rows else None

    def show_selected_class(self):
        item = self.selected_class()
        code = item.data(ENROLLMENT_CODE_ROLE) if item is not None else None
        self.enrollment_code.setText(code or "")
        self.roster_table.setRowCount(0)
        message = "Loading student roster…" if item is not None else "Select a class to view its roster."
        self.roster_status.setText(message)
        self.load_roster()
        self.update_roster_timer()

    def load_classes(self):
        # Remove previously displayed records
        self.table.setRowCount(0)

        try:
            classes = self.api_client.get_classes()

        except (httpx.HTTPError, ValueError):
            self.status.setText("Unable to retrieve classes.")
            return

        if not classes:
            self.status.setText("You have not created any classes yet.")
            return

        self.table.setRowCount(len(classes))

        for row, course in enumerate(classes):

            name_item = QTableWidgetItem(course["course_name"])

            # Store the class ID for future roster access
            name_item.setData(
                Qt.ItemDataRole.UserRole,
                course["id"]
            )

            name_item.setData(ENROLLMENT_CODE_ROLE, course.get("enrollment_code"))
            self.table.setItem(row, 0, name_item)

            self.table.setItem(
                row, 1, QTableWidgetItem(course["crn"])
            )

            self.table.setItem(
                row, 2, QTableWidgetItem(course["semester"])
            )

        self.status.setText(
            f"Classes taught: {len(classes)}"
        )

    def load_roster(self):
        class_item = self.selected_class()
        if class_item is None or not self.isVisible() or self.roster_request_pending:
            return

        request = RosterRequest(
            self.api_client.get_class_roster,
            class_item.data(Qt.ItemDataRole.UserRole),
        )
        request.signals.finished.connect(self.show_roster, Qt.ConnectionType.QueuedConnection)
        self.roster_request_pending = True
        QThreadPool.globalInstance().start(request)

    @Slot(int, object)
    def show_roster(self, class_id, students):
        self.roster_request_pending = False
        class_item = self.selected_class()
        if class_item is None or not self.isVisible():
            return
        if class_item.data(Qt.ItemDataRole.UserRole) != class_id:
            self.load_roster()
            return
        if students is None:
            self.roster_table.setRowCount(0)
            self.roster_status.setText(
                "Unable to retrieve student roster."
            )
            return

        # Populate the roster
        self.roster_table.setRowCount(len(students))

        for index, student in enumerate(students):
            for column, field in enumerate(("name", "email")):
                item = self.roster_table.item(index, column)
                if item is None:
                    self.roster_table.setItem(index, column, QTableWidgetItem(student[field]))
                else:
                    item.setText(student[field])

        student_count = len(students)
        student_label = "student" if student_count == 1 else "students"
        self.roster_status.setText(f"{class_item.text()} | {student_count} enrolled {student_label}")
