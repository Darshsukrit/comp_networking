"""Application header bar with workspace context and simulation controls."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from frontend.styles.palette import Colors


class HeaderBar(QFrame):
    """Top workspace header showing current page, simulation state, and actions."""

    open_file_requested = pyqtSignal()
    save_file_requested = pyqtSignal()
    validate_requested = pyqtSignal()
    start_sim_requested = pyqtSignal()
    stop_sim_requested = pyqtSignal()
    reset_sim_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(54)
        self.setStyleSheet(
            f"HeaderBar {{ background-color: {Colors.BG_SURFACE}; border-bottom: 1px solid {Colors.BORDER}; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 8, 20, 8)
        layout.setSpacing(10)

        self._title = QLabel("Topology Canvas")
        self._title.setStyleSheet(f"font-size: 15px; font-weight: 600; color: {Colors.TEXT_PRIMARY};")
        layout.addWidget(self._title)

        self._state_pill = QLabel("CREATED")
        self._state_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._state_pill)

        layout.addStretch(1)

        self._open_btn = QPushButton("Open JSON")
        self._open_btn.clicked.connect(self.open_file_requested.emit)
        self._save_btn = QPushButton("Save JSON")
        self._save_btn.clicked.connect(self.save_file_requested.emit)
        self._validate_btn = QPushButton("Validate")
        self._validate_btn.clicked.connect(self.validate_requested.emit)

        self._start_btn = QPushButton("Start Sim")
        self._start_btn.setObjectName("SuccessButton")
        self._start_btn.clicked.connect(self.start_sim_requested.emit)

        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setObjectName("DangerButton")
        self._stop_btn.clicked.connect(self.stop_sim_requested.emit)

        self._reset_btn = QPushButton("Reset")
        self._reset_btn.clicked.connect(self.reset_sim_requested.emit)

        for btn in (
            self._open_btn,
            self._save_btn,
            self._validate_btn,
            self._start_btn,
            self._stop_btn,
            self._reset_btn,
        ):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            layout.addWidget(btn)

        self.update_simulation_state("CREATED")

    def set_page_title(self, title: str) -> None:
        self._title.setText(title)

    def update_simulation_state(self, state: str) -> None:
        self._state_pill.setText(state)
        if state == "RUNNING":
            fg, bg, border = Colors.GREEN, Colors.GREEN_BG, Colors.GREEN
        elif state == "READY":
            fg, bg, border = Colors.CYAN, Colors.CYAN_GLOW, Colors.CYAN_DIM
        elif state == "ERROR":
            fg, bg, border = Colors.RED, Colors.RED_BG, Colors.RED
        else:
            fg, bg, border = Colors.TEXT_SECONDARY, Colors.BG_SECONDARY, Colors.BORDER

        self._state_pill.setStyleSheet(
            f"font-size: 11px; font-weight: 700; color: {fg}; background-color: {bg}; "
            f"border: 1px solid {border}; border-radius: 10px; padding: 2px 10px;"
        )
        self._start_btn.setEnabled(state in ("CREATED", "CONFIGURED", "READY", "STOPPED"))
        self._stop_btn.setEnabled(state == "RUNNING")
