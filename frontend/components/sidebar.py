"""Left navigation sidebar for VLANWeaver."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QPushButton,
    QLabel,
    QButtonGroup,
    QWidget,
)

from frontend.styles.palette import Colors
from .icons import make_icon


NAV_ITEMS = [
    ("overview", "Overview", "overview"),
    ("topology", "Topology Canvas", "topology"),
    ("vlans", "VLAN Management", "vlan"),
    ("switches", "Switches && Ports", "switch"),
    ("simulator", "Packet Simulator", "simulator"),
    ("mac_table", "MAC Address Table", "mac"),
    ("inspector", "Packet Inspector", "inspector"),
    ("pcap", "PCAP Export", "pcap"),
]


class Sidebar(QFrame):
    """Left navigation rail with clean icon + label buttons."""

    page_selected = pyqtSignal(str)
    load_demo_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(228)
        self.setStyleSheet(
            f"Sidebar {{ background-color: {Colors.BG_SURFACE}; border-right: 1px solid {Colors.BORDER}; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 14)
        layout.setSpacing(4)

        # Brand block
        brand = QLabel("VLANWeaver")
        brand.setStyleSheet(
            f"font-size: 16px; font-weight: 700; color: {Colors.TEXT_PRIMARY}; padding-left: 6px;"
        )
        subtitle = QLabel("802.1Q L2 WORKBENCH")
        subtitle.setStyleSheet(
            f"font-size: 10px; font-weight: 600; color: {Colors.CYAN}; letter-spacing: 1px; padding-left: 6px; margin-bottom: 12px;"
        )
        layout.addWidget(brand)
        layout.addWidget(subtitle)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

        for key, label, icon_name in NAV_ITEMS:
            btn = QPushButton(f"  {label}")
            btn.setCheckable(True)
            btn.setIcon(make_icon(icon_name, Colors.TEXT_SECONDARY, 16))
            btn.setIconSize(QSize(16, 16))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._button_style())
            btn.clicked.connect(lambda checked, k=key: self.page_selected.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch(1)

        # L2 Scope Reminder Card
        scope_box = QFrame()
        scope_box.setStyleSheet(
            f"QFrame {{ background-color: {Colors.BG_SECONDARY}; border: 1px solid {Colors.BORDER}; border-radius: 6px; }}"
        )
        sb_layout = QVBoxLayout(scope_box)
        sb_layout.setContentsMargins(10, 10, 10, 10)
        sb_layout.setSpacing(6)
        scope_title = QLabel("Layer 2 Scope")
        scope_title.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {Colors.TEXT_PRIMARY}; border: none;")
        scope_desc = QLabel("802.1Q tagging & trunking.\nCross-VLAN traffic is dropped.")
        scope_desc.setWordWrap(True)
        scope_desc.setStyleSheet(f"font-size: 11px; color: {Colors.TEXT_MUTED}; border: none;")
        demo_btn = QPushButton("Load Campus Demo")
        demo_btn.setObjectName("PrimaryButton")
        demo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        demo_btn.clicked.connect(self.load_demo_requested.emit)
        sb_layout.addWidget(scope_title)
        sb_layout.addWidget(scope_desc)
        sb_layout.addWidget(demo_btn)
        layout.addWidget(scope_box)

        self.set_active("topology")

    def set_active(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)
        for k, btn in self._buttons.items():
            icon_name = next(i for key_i, _, i in NAV_ITEMS if key_i == k)
            color = Colors.CYAN if k == key else Colors.TEXT_SECONDARY
            btn.setIcon(make_icon(icon_name, color, 16))

    @staticmethod
    def _button_style() -> str:
        return f"""
        QPushButton {{
            text-align: left;
            padding: 8px 10px;
            border: 1px solid transparent;
            border-radius: 6px;
            background-color: transparent;
            color: {Colors.TEXT_SECONDARY};
            font-size: 13px;
            font-weight: 500;
        }}
        QPushButton:hover {{
            background-color: {Colors.BG_SECONDARY};
            color: {Colors.TEXT_PRIMARY};
        }}
        QPushButton:checked {{
            background-color: rgba(0, 212, 255, 0.10);
            color: {Colors.CYAN};
            border: 1px solid rgba(0, 212, 255, 0.30);
            font-weight: 600;
        }}
        """
