"""Floating vertical tool palette for the interactive topology canvas."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QToolButton, QWidget

from frontend.styles.palette import Colors
from .icons import make_icon


class DevicePalette(QFrame):
    """Compact floating vertical palette inspired by professional network editors."""

    mode_changed = pyqtSignal(str)          # "select" | "connect"
    add_switch_requested = pyqtSignal()
    add_device_requested = pyqtSignal()
    zoom_in_requested = pyqtSignal()
    zoom_out_requested = pyqtSignal()
    fit_view_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(46)
        self.setStyleSheet(
            f"""
            DevicePalette {{
                background-color: {Colors.BG_SURFACE};
                border: 1px solid {Colors.BORDER};
                border-radius: 10px;
            }}
            QToolButton {{
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 6px;
            }}
            QToolButton:hover {{
                background-color: {Colors.BG_SECONDARY};
                border-color: {Colors.BORDER_LIGHT};
            }}
            QToolButton:checked {{
                background-color: rgba(0, 212, 255, 0.14);
                border-color: {Colors.CYAN_DIM};
            }}
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 8, 5, 8)
        layout.setSpacing(6)

        self._select_btn = self._make_btn("select", "Select / Move Devices", checkable=True, checked=True)
        self._connect_btn = self._make_btn("connect", "Connect Two Ports", checkable=True)
        self._add_sw_btn = self._make_btn("switch", "Add Layer 2 Switch")
        self._add_pc_btn = self._make_btn("end_device", "Add End Device (PC)")
        self._zoom_in_btn = self._make_btn("zoom_in", "Zoom In")
        self._zoom_out_btn = self._make_btn("zoom_out", "Zoom Out")
        self._fit_btn = self._make_btn("fit", "Fit Topology to View")

        self._select_btn.clicked.connect(lambda: self.set_mode("select"))
        self._connect_btn.clicked.connect(lambda: self.set_mode("connect"))
        self._add_sw_btn.clicked.connect(self.add_switch_requested.emit)
        self._add_pc_btn.clicked.connect(self.add_device_requested.emit)
        self._zoom_in_btn.clicked.connect(self.zoom_in_requested.emit)
        self._zoom_out_btn.clicked.connect(self.zoom_out_requested.emit)
        self._fit_btn.clicked.connect(self.fit_view_requested.emit)

        for w in (
            self._select_btn,
            self._connect_btn,
            self._separator(),
            self._add_sw_btn,
            self._add_pc_btn,
            self._separator(),
            self._zoom_in_btn,
            self._zoom_out_btn,
            self._fit_btn,
        ):
            layout.addWidget(w, alignment=Qt.AlignmentFlag.AlignHCenter)

    def set_mode(self, mode: str) -> None:
        self._select_btn.setChecked(mode == "select")
        self._connect_btn.setChecked(mode == "connect")
        self.mode_changed.emit(mode)

    def _make_btn(self, icon_name: str, tooltip: str, checkable: bool = False, checked: bool = False) -> QToolButton:
        btn = QToolButton(self)
        btn.setIcon(make_icon(icon_name, Colors.TEXT_PRIMARY, 18))
        btn.setIconSize(QSize(18, 18))
        btn.setToolTip(tooltip)
        btn.setCheckable(checkable)
        btn.setChecked(checked)
        btn.setFixedSize(34, 34)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _separator(self) -> QFrame:
        line = QFrame(self)
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedSize(26, 1)
        line.setStyleSheet(f"background-color: {Colors.BORDER};")
        return line
