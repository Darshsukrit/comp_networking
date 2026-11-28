"""Contextual property inspector for selected devices and links."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QListWidget,
    QWidget,
)

from vlanweaver.config import DeviceConfig, LinkConfig
from frontend.styles.palette import Colors


class InspectorPanel(QFrame):
    """Displays selected device or link properties with contextual actions."""

    add_port_requested = pyqtSignal(str)
    connect_from_requested = pyqtSignal(str)
    remove_device_requested = pyqtSignal(str)
    remove_link_requested = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(280)
        self.setStyleSheet(
            f"InspectorPanel {{ background-color: {Colors.BG_SURFACE}; border-left: 1px solid {Colors.BORDER}; }}"
        )

        self._device_id: str | None = None
        self._link_id: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self._header = QLabel("Inspector")
        self._header.setObjectName("SectionTitle")
        layout.addWidget(self._header)

        self._summary = QLabel("Select a device or link on the canvas to inspect its configuration.")
        self._summary.setWordWrap(True)
        self._summary.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 12px;")
        layout.addWidget(self._summary)

        self._ports_label = QLabel("Ports")
        self._ports_label.setObjectName("SectionTitle")
        self._ports_label.setVisible(False)
        layout.addWidget(self._ports_label)

        self._ports_list = QListWidget()
        self._ports_list.setVisible(False)
        layout.addWidget(self._ports_list, 1)

        btn_row = QHBoxLayout()
        self._add_port_btn = QPushButton("+ Port")
        self._add_port_btn.setObjectName("PrimaryButton")
        self._add_port_btn.clicked.connect(lambda: self._device_id and self.add_port_requested.emit(self._device_id))

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.clicked.connect(lambda: self._device_id and self.connect_from_requested.emit(self._device_id))

        self._delete_btn = QPushButton("Remove")
        self._delete_btn.setObjectName("DangerButton")
        self._delete_btn.clicked.connect(self._on_delete)

        for b in (self._add_port_btn, self._connect_btn, self._delete_btn):
            b.setVisible(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_row.addWidget(b)
        layout.addLayout(btn_row)
        layout.addStretch(1)

    def show_empty(self) -> None:
        self._device_id = None
        self._link_id = None
        self._header.setText("Inspector")
        self._summary.setText("Select a device or link on the canvas to inspect its configuration.")
        self._ports_label.setVisible(False)
        self._ports_list.setVisible(False)
        for b in (self._add_port_btn, self._connect_btn, self._delete_btn):
            b.setVisible(False)

    def show_device(self, dev: DeviceConfig) -> None:
        self._device_id = dev.device_id
        self._link_id = None
        self._header.setText(f"{dev.device_id}")
        kind = "Layer 2 Switch" if dev.device_type == "switch" else "End Device"
        self._summary.setText(f"Type: {kind}\nMAC: {dev.mac_address}\nPorts: {len(dev.ports)}")

        self._ports_list.clear()
        for p in dev.ports:
            if p.port_type == "access":
                desc = f"{p.port_id}  [ACCESS · VLAN {p.access_vlan}]"
            else:
                desc = f"{p.port_id}  [TRUNK · {p.allowed_vlans}]"
            self._ports_list.addItem(desc)

        self._ports_label.setVisible(True)
        self._ports_list.setVisible(True)
        self._add_port_btn.setVisible(True)
        self._connect_btn.setVisible(True)
        self._delete_btn.setVisible(True)

    def show_link(self, link: LinkConfig) -> None:
        self._device_id = None
        self._link_id = link.link_id
        self._header.setText(f"Link {link.link_id}")
        self._summary.setText(
            f"Type: {link.link_type.upper()}\n"
            f"Endpoint A: {link.endpoint_a_device}:{link.endpoint_a_port}\n"
            f"Endpoint B: {link.endpoint_b_device}:{link.endpoint_b_port}"
        )
        self._ports_label.setVisible(False)
        self._ports_list.setVisible(False)
        self._add_port_btn.setVisible(False)
        self._connect_btn.setVisible(False)
        self._delete_btn.setVisible(True)

    def _on_delete(self) -> None:
        if self._device_id:
            self.remove_device_requested.emit(self._device_id)
        elif self._link_id:
            self.remove_link_requested.emit(self._link_id)
