"""Small monochrome sidebar icons drawn with Qt at supported pixel densities."""

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton

from desktop.ui.tokens import COLORS, ICON

# Each stroke is a sequence of points in a 16-unit square.
FOLDER = (((2, 5), (2, 13), (14, 13), (14, 5), (8, 5), (6, 3), (2, 3), (2, 5)),)
LIST = (((6, 4), (14, 4)), ((6, 8), (14, 8)), ((6, 12), (14, 12)),
        ((2, 4), (3, 4)), ((2, 8), (3, 8)), ((2, 12), (3, 12)))
ICONS = {
    "Dashboard": (((2, 7), (8, 2), (14, 7), (14, 14), (2, 14), (2, 7)),
                  ((6, 14), (6, 9), (10, 9), (10, 14))),
    "My Classes": (((2, 3), (7, 3), (8, 5), (9, 3), (14, 3), (14, 12), (9, 12),
                    (8, 14), (7, 12), (2, 12), (2, 3)), ((8, 5), (8, 14))),
    "My Projects": FOLDER,
    "My Tasks": LIST,
    "Class Projects": FOLDER,
    "Project Workspace": (((2, 3), (14, 3), (14, 13), (2, 13), (2, 3)),
                          ((2, 7), (14, 7)), ((6, 7), (6, 13))),
    "Reviews / Progress": (((2, 2), (2, 14), (14, 14)), ((6, 11), (6, 8)),
                           ((9, 11), (9, 5)), ((12, 11), (12, 3))),
    "Settings": (((2, 4), (14, 4)), ((2, 8), (14, 8)), ((2, 12), (14, 12)),
                 ((5, 2), (5, 6)), ((11, 6), (11, 10)), ((7, 10), (7, 14))),
    "Sign Out": (((8, 2), (3, 2), (3, 14), (8, 14)),
                 ((7, 8), (14, 8)), ((11, 5), (14, 8), (11, 11))),
}


def set_navigation_icon(widget: QAbstractButton, destination: str) -> None:
    icon = QIcon()
    for density in (1, 2, 3):
        pixmap = QPixmap(ICON * density, ICON * density)
        pixmap.setDevicePixelRatio(density)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(ICON / 16, ICON / 16)
        painter.setPen(QPen(QColor(COLORS["nav_secondary"]), 1.35,
                            Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        for stroke in ICONS[destination]:
            painter.drawPolyline([QPointF(x, y) for x, y in stroke])
        painter.end()
        icon.addPixmap(pixmap)
    widget.setIcon(icon)
    widget.setIconSize(QSize(ICON, ICON))
