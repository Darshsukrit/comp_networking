"""Dedicated right-side simulation panel for the Topology workspace."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QWidget,
    QToolButton,
)

from vlanweaver.config import NetworkConfig
from vlanweaver.models import PacketResult, BROADCAST_MAC
from frontend.styles.palette import Colors
from .icons import make_icon


class SimulationPanel(QFrame):
    """Right-side simulation panel: quick packet launch + recorded trace playback."""

    run_packet_requested = pyqtSignal(str, str, str, int, bytes, bool)  # src_dev, src_port, dst_mac, ethertype, payload, autoplay
    play_requested = pyqtSignal()
    pause_requested = pyqtSignal()
    step_fwd_requested = pyqtSignal()
    step_back_requested = pyqtSignal()
    reset_playback_requested = pyqtSignal()
    step_selected = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(340)
        self.setStyleSheet(
            f"SimulationPanel {{ background-color: {Colors.BG_SURFACE}; border-left: 1px solid {Colors.BORDER}; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QLabel("Simulation Panel")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        # Quick Packet Launcher
        launcher = QFrame()
        launcher.setObjectName("ElevatedCard")
        ll = QVBoxLayout(launcher)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        self._src_combo = QComboBox()
        self._dst_combo = QComboBox()
        self._payload_edit = QLineEdit("hello-vlan")
        self._payload_edit.setPlaceholderText("Payload ASCII")

        self._send_btn = QPushButton("Send && Trace Packet")
        self._send_btn.setObjectName("PrimaryButton")
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.clicked.connect(self._on_send)

        ll.addWidget(QLabel("Source End Device"))
        ll.addWidget(self._src_combo)
        ll.addWidget(QLabel("Destination (Device or Broadcast)"))
        ll.addWidget(self._dst_combo)
        ll.addWidget(QLabel("Payload"))
        ll.addWidget(self._payload_edit)
        ll.addWidget(self._send_btn)
        layout.addWidget(launcher)

        # Trace Playback Controls (honest: steps through recorded backend trace)
        pb_label = QLabel("Trace Playback (Backend Sequence)")
        pb_label.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {Colors.TEXT_SECONDARY};")
        layout.addWidget(pb_label)

        pb_row = QHBoxLayout()
        pb_row.setSpacing(6)
        self._reset_btn = self._ctrl_btn("reset", "Reset Trace to Step 1", self.reset_playback_requested.emit)
        self._back_btn = self._ctrl_btn("step_back", "Step Back", self.step_back_requested.emit)
        self._play_btn = self._ctrl_btn("play", "Play Trace", self.play_requested.emit)
        self._pause_btn = self._ctrl_btn("pause", "Pause Trace", self.pause_requested.emit)
        self._fwd_btn = self._ctrl_btn("step_fwd", "Step Forward", self.step_fwd_requested.emit)
        for b in (self._reset_btn, self._back_btn, self._play_btn, self._pause_btn, self._fwd_btn):
            pb_row.addWidget(b)
        pb_row.addStretch(1)
        self._step_badge = QLabel("0 / 0")
        self._step_badge.setObjectName("MonoText")
        pb_row.addWidget(self._step_badge)
        layout.addLayout(pb_row)

        # Result summary banner
        self._result_banner = QLabel("Run a packet to inspect backend switching trace.")
        self._result_banner.setWordWrap(True)
        self._result_banner.setStyleSheet(
            f"background-color: {Colors.BG_SECONDARY}; border: 1px solid {Colors.BORDER}; "
            f"border-radius: 6px; padding: 8px; font-size: 12px; color: {Colors.TEXT_SECONDARY};"
        )
        layout.addWidget(self._result_banner)

        # Event list table
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["#", "Device", "VLAN", "Action"])
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._table.cellClicked.connect(lambda r, _c: self.step_selected.emit(r))
        layout.addWidget(self._table, 1)

        # Active step detail
        self._detail_label = QLabel("")
        self._detail_label.setWordWrap(True)
        self._detail_label.setStyleSheet(
            f"background-color: {Colors.BG_CANVAS}; border: 1px solid {Colors.BORDER}; "
            f"border-radius: 6px; padding: 8px; font-size: 11px; color: {Colors.TEXT_PRIMARY};"
        )
        self._detail_label.setMinimumHeight(56)
        layout.addWidget(self._detail_label)

    def _ctrl_btn(self, icon_name: str, tip: str, slot) -> QToolButton:
        b = QToolButton()
        b.setIcon(make_icon(icon_name, Colors.TEXT_PRIMARY, 15))
        b.setIconSize(QSize(15, 15))
        b.setToolTip(tip)
        b.setFixedSize(30, 30)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def refresh_devices(self, config: NetworkConfig) -> None:
        prev_src = self._src_combo.currentData()
        prev_dst = self._dst_combo.currentData()
        self._src_combo.clear()
        self._dst_combo.clear()

        end_devs = [d for d in config.devices if d.device_type == "end_device"]
        for d in end_devs:
            port_id = d.ports[0].port_id if d.ports else "Port1"
            vlan_str = f"V{d.ports[0].access_vlan}" if (d.ports and d.ports[0].access_vlan) else "No VLAN"
            self._src_combo.addItem(f"{d.device_id} ({vlan_str})", (d.device_id, port_id))
            self._dst_combo.addItem(f"{d.device_id} ({d.mac_address})", d.mac_address)

        self._dst_combo.addItem(f"Broadcast ({BROADCAST_MAC})", BROADCAST_MAC)

        if prev_src:
            idx = self._src_combo.findData(prev_src)
            if idx >= 0:
                self._src_combo.setCurrentIndex(idx)
        if prev_dst:
            idx = self._dst_combo.findData(prev_dst)
            if idx >= 0:
                self._dst_combo.setCurrentIndex(idx)
        elif self._dst_combo.count() > 1:
            self._dst_combo.setCurrentIndex(1)

    def update_trace(self, result: PacketResult | None, step_idx: int, is_playing: bool) -> None:
        self._table.setRowCount(0)
        self._play_btn.setEnabled(not is_playing and result is not None)
        self._pause_btn.setEnabled(is_playing)

        if result is None or not result.processing_trace:
            self._step_badge.setText("0 / 0")
            self._result_banner.setText("Run a packet to inspect backend switching trace.")
            self._result_banner.setStyleSheet(
                f"background-color: {Colors.BG_SECONDARY}; border: 1px solid {Colors.BORDER}; "
                f"border-radius: 6px; padding: 8px; font-size: 12px; color: {Colors.TEXT_SECONDARY};"
            )
            self._detail_label.setText("")
            return

        trace = result.processing_trace
        self._table.setRowCount(len(trace))
        for i, item in enumerate(trace):
            self._table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self._table.setItem(i, 1, QTableWidgetItem(f"{item['switch']}:{item['port']}"))
            self._table.setItem(i, 2, QTableWidgetItem(str(item["vlan"] or "-")))
            act_item = QTableWidgetItem(item["action"])
            if item["action"] == "delivered":
                act_item.setForeground(QColor(Colors.GREEN))
            elif item["action"] == "dropped":
                act_item.setForeground(QColor(Colors.RED))
            elif item["action"] in ("tagged", "untagged"):
                act_item.setForeground(QColor(Colors.AMBER))
            else:
                act_item.setForeground(QColor(Colors.CYAN))
            self._table.setItem(i, 3, act_item)

        if result.delivered:
            self._result_banner.setText(
                f"DELIVERED to {result.destination_device or 'VLAN members'} · "
                f"VLAN {result.assigned_vlan} · Trunks: {result.trunk_crossings}"
            )
            self._result_banner.setStyleSheet(
                f"background-color: {Colors.GREEN_BG}; border: 1px solid {Colors.GREEN}; "
                f"border-radius: 6px; padding: 8px; font-size: 12px; font-weight: 600; color: {Colors.GREEN};"
            )
        else:
            self._result_banner.setText(f"DROPPED: {result.drop_reason or 'Not delivered'}")
            self._result_banner.setStyleSheet(
                f"background-color: {Colors.RED_BG}; border: 1px solid {Colors.RED}; "
                f"border-radius: 6px; padding: 8px; font-size: 12px; font-weight: 600; color: {Colors.RED};"
            )

        if 0 <= step_idx < len(trace):
            self._step_badge.setText(f"{step_idx + 1} / {len(trace)}")
            self._table.selectRow(step_idx)
            cur = trace[step_idx]
            self._detail_label.setText(f"[{cur['stage']}] {cur['detail']}")
        else:
            self._step_badge.setText(f"0 / {len(trace)}")

    def _on_send(self) -> None:
        src = self._src_combo.currentData()
        dst = self._dst_combo.currentData()
        if not src or not dst:
            return
        payload = self._payload_edit.text().encode("utf-8", errors="replace")
        self.run_packet_requested.emit(src[0], src[1], dst, 0x0800, payload, True)
