"""Guided and Manual Packet Simulator View."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QFormLayout,
    QComboBox,
    QLineEdit,
    QPushButton,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFrame,
    QSplitter,
)

from vlanweaver.models import PacketResult, BROADCAST_MAC, MACAddress
from frontend.core.application_controller import ApplicationController
from frontend.styles.palette import Colors


class SimulatorView(QWidget):
    """Guided scenarios and Manual packet construction & trace inspection."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Packet Simulator")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Guided & Manual Tabs
        tabs = QTabWidget()
        tabs.addTab(self._build_guided_tab(), "Guided Scenarios")
        tabs.addTab(self._build_manual_tab(), "Manual Packet Builder")
        splitter.addWidget(tabs)

        # Right: Execution Result & Trace
        res_frame = QFrame()
        res_frame.setObjectName("Card")
        rl = QVBoxLayout(res_frame)
        rl.setContentsMargins(16, 16, 16, 16)
        rl.setSpacing(10)

        res_hdr = QLabel("Simulation Result & Backend Trace")
        res_hdr.setObjectName("SectionTitle")
        rl.addWidget(res_hdr)

        self._outcome_lbl = QLabel("No packet executed yet.")
        self._outcome_lbl.setWordWrap(True)
        self._outcome_lbl.setStyleSheet(
            f"background-color: {Colors.BG_SECONDARY}; border: 1px solid {Colors.BORDER}; "
            f"border-radius: 6px; padding: 10px; font-size: 12px;"
        )
        rl.addWidget(self._outcome_lbl)

        self._trace_table = QTableWidget(0, 5)
        self._trace_table.setHorizontalHeaderLabels(["Stage", "Device:Port", "VLAN", "Action", "Detail"])
        self._trace_table.verticalHeader().setVisible(False)
        self._trace_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._trace_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._trace_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._trace_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._trace_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._trace_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        rl.addWidget(self._trace_table, 1)

        splitter.addWidget(res_frame)
        splitter.setSizes([380, 620])
        layout.addWidget(splitter, 1)

        self.refresh()

    def _build_guided_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(14, 14, 14, 14)
        vl.setSpacing(10)

        intro = QLabel(
            "Run canonical Layer 2 scenarios against the Campus Demo topology. "
            "Each scenario executes a real packet through VLANWeaverBackend."
        )
        intro.setWordWrap(True)
        intro.setObjectName("MutedText")
        vl.addWidget(intro)

        scenarios = [
            (
                "1. Same-VLAN Unicast (PC1 -> PC2, VLAN 10)",
                "Forwards within SW1 on VLAN 10 without crossing the trunk.",
                "PC1", "Port1", "00:00:00:00:00:02", 0x0800, b"same-switch-v10",
            ),
            (
                "2. Cross-Switch Trunk Unicast (PC1 -> PC5, VLAN 10)",
                "Tags frame with 802.1Q VID=10 across SW1:Trunk1 <-> SW2:Trunk2.",
                "PC1", "Port1", "00:00:00:00:00:05", 0x0800, b"trunk-cross-v10",
            ),
            (
                "3. Broadcast Isolation (PC1 -> Broadcast, VLAN 10)",
                "Floods to VLAN 10 members (PC2, PC5, PC6) only; VLAN 20 isolated.",
                "PC1", "Port1", BROADCAST_MAC, 0x0806, b"arp-broadcast-v10",
            ),
            (
                "4. Cross-VLAN Isolation (PC1 VLAN 10 -> PC3 VLAN 20)",
                "Layer 2 only (no L3 router): destination unreachable, packet dropped.",
                "PC1", "Port1", "00:00:00:00:00:03", 0x0800, b"cross-vlan-drop",
            ),
        ]

        for title, desc, src_d, src_p, dst_m, etype, payload in scenarios:
            card = QFrame()
            card.setObjectName("ElevatedCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(6)
            t = QLabel(title)
            t.setStyleSheet("font-weight: 600;")
            d = QLabel(desc)
            d.setWordWrap(True)
            d.setObjectName("MutedText")
            btn = QPushButton("Run Scenario")
            btn.setObjectName("PrimaryButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(
                lambda _c, sd=src_d, sp=src_p, dm=dst_m, et=etype, pl=payload: self._run_guided(sd, sp, dm, et, pl)
            )
            cl.addWidget(t)
            cl.addWidget(d)
            cl.addWidget(btn)
            vl.addWidget(card)

        vl.addStretch(1)
        return w

    def _build_manual_tab(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(14, 14, 14, 14)
        vl.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self._src_dev = QComboBox()
        self._src_dev.currentIndexChanged.connect(self._populate_src_ports)
        self._src_port = QComboBox()
        self._dst_preset = QComboBox()
        self._dst_preset.currentIndexChanged.connect(self._on_dst_preset_changed)
        self._dst_mac = QLineEdit()
        self._dst_mac.setPlaceholderText("AA:BB:CC:DD:EE:FF")

        self._ethertype = QComboBox()
        self._ethertype.addItem("0x0800 (IPv4)", 0x0800)
        self._ethertype.addItem("0x0806 (ARP)", 0x0806)
        self._ethertype.addItem("0x86DD (IPv6)", 0x86DD)

        self._payload = QLineEdit("VLANWeaver-Payload")

        form.addRow("Source Device", self._src_dev)
        form.addRow("Source Port", self._src_port)
        form.addRow("Destination Preset", self._dst_preset)
        form.addRow("Destination MAC", self._dst_mac)
        form.addRow("EtherType", self._ethertype)
        form.addRow("Payload (ASCII)", self._payload)
        vl.addLayout(form)

        self._manual_err = QLabel("")
        self._manual_err.setStyleSheet(f"color: {Colors.RED}; font-size: 12px;")
        self._manual_err.setWordWrap(True)
        vl.addWidget(self._manual_err)

        run_btn = QPushButton("Execute Packet Simulation")
        run_btn.setObjectName("PrimaryButton")
        run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        run_btn.clicked.connect(self._run_manual)
        vl.addWidget(run_btn)
        vl.addStretch(1)
        return w

    def refresh(self) -> None:
        cfg = self.controller.adapter.config
        self._src_dev.clear()
        self._dst_preset.clear()
        for d in cfg.devices:
            if d.device_type == "end_device":
                self._src_dev.addItem(f"{d.device_id} ({d.mac_address})", d.device_id)
                self._dst_preset.addItem(f"{d.device_id} ({d.mac_address})", d.mac_address)
        self._dst_preset.addItem(f"Broadcast ({BROADCAST_MAC})", BROADCAST_MAC)
        self._dst_preset.addItem("Custom MAC...", "")
        self._populate_src_ports()
        self._on_dst_preset_changed()
        self.display_result(self.controller.state.active_result)

    def _populate_src_ports(self) -> None:
        self._src_port.clear()
        did = self._src_dev.currentData()
        dev = self.controller.adapter.get_device_config(did) if did else None
        if dev:
            for p in dev.ports:
                self._src_port.addItem(f"{p.port_id} (VLAN {p.access_vlan})", p.port_id)

    def _on_dst_preset_changed(self) -> None:
        mac = self._dst_preset.currentData()
        if mac:
            self._dst_mac.setText(mac)

    def _ensure_running_if_demo(self) -> bool:
        state = self.controller.adapter.get_simulation_state()["state"]
        if state != "RUNNING":
            return self.controller.start_simulation()
        return True

    def _run_guided(self, src_dev: str, src_port: str, dst_mac: str, ethertype: int, payload: bytes) -> None:
        if self.controller.adapter.get_device_config(src_dev) is None:
            self.controller.load_campus_demo()
        if not self._ensure_running_if_demo():
            return
        self.controller.run_packet_async(src_dev, src_port, dst_mac, ethertype, payload, auto_play_trace=False)

    def _run_manual(self) -> None:
        self._manual_err.setText("")
        src_dev = self._src_dev.currentData()
        src_port = self._src_port.currentData()
        dst_mac = self._dst_mac.text().strip().upper()
        if not src_dev or not src_port:
            self._manual_err.setText("Select a valid source end device and port.")
            return
        if not MACAddress.is_valid(dst_mac):
            self._manual_err.setText("Invalid destination MAC address (expected AA:BB:CC:DD:EE:FF).")
            return
        if not self._ensure_running_if_demo():
            return
        payload = self._payload.text().encode("utf-8", errors="replace")
        self.controller.run_packet_async(
            src_dev,
            src_port,
            dst_mac,
            int(self._ethertype.currentData()),
            payload,
            auto_play_trace=False,
        )

    def display_result(self, result: PacketResult | None) -> None:
        self._trace_table.setRowCount(0)
        if result is None:
            self._outcome_lbl.setText("No packet executed yet.")
            self._outcome_lbl.setStyleSheet(
                f"background-color: {Colors.BG_SECONDARY}; border: 1px solid {Colors.BORDER}; "
                f"border-radius: 6px; padding: 10px; font-size: 12px; color: {Colors.TEXT_SECONDARY};"
            )
            return

        if result.delivered:
            self._outcome_lbl.setText(
                f"DELIVERED  |  {result.source_device} -> {result.destination_device or 'VLAN Members'}  "
                f"|  VLAN {result.assigned_vlan}  |  Trunk Crossings: {result.trunk_crossings}  "
                f"|  Egress Ports: {', '.join(result.egress_ports) or '-'}"
            )
            self._outcome_lbl.setStyleSheet(
                f"background-color: {Colors.GREEN_BG}; border: 1px solid {Colors.GREEN}; "
                f"border-radius: 6px; padding: 10px; font-weight: 600; color: {Colors.GREEN};"
            )
        else:
            self._outcome_lbl.setText(
                f"DROPPED  |  {result.source_device} -> {result.dst_mac}  "
                f"|  Reason: {result.drop_reason}"
            )
            self._outcome_lbl.setStyleSheet(
                f"background-color: {Colors.RED_BG}; border: 1px solid {Colors.RED}; "
                f"border-radius: 6px; padding: 10px; font-weight: 600; color: {Colors.RED};"
            )

        trace = result.processing_trace
        self._trace_table.setRowCount(len(trace))
        for i, t in enumerate(trace):
            self._trace_table.setItem(i, 0, QTableWidgetItem(t["stage"]))
            self._trace_table.setItem(i, 1, QTableWidgetItem(f"{t['switch']}:{t['port']}"))
            self._trace_table.setItem(i, 2, QTableWidgetItem(str(t["vlan"] or "-")))
            act = QTableWidgetItem(t["action"])
            if t["action"] == "delivered":
                act.setForeground(QColor(Colors.GREEN))
            elif t["action"] == "dropped":
                act.setForeground(QColor(Colors.RED))
            elif t["action"] in ("tagged", "untagged"):
                act.setForeground(QColor(Colors.AMBER))
            else:
                act.setForeground(QColor(Colors.CYAN))
            self._trace_table.setItem(i, 3, act)
            self._trace_table.setItem(i, 4, QTableWidgetItem(t["detail"]))
