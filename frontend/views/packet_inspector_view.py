"""Packet Inspector View — 802.1Q header decoder, forwarding decisions, and hex dump."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QLabel,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QPlainTextEdit,
)

from frontend.core.application_controller import ApplicationController
from frontend.styles.typography import Fonts


class PacketInspectorView(QWidget):
    """Structured Ethernet & IEEE 802.1Q packet inspection."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Packet & 802.1Q Frame Inspector")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Packet History List
        left = QFrame()
        left.setObjectName("Card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.addWidget(QLabel("Captured Simulation Packets"))
        self._pkt_list = QListWidget()
        self._pkt_list.currentRowChanged.connect(self._on_packet_selected)
        ll.addWidget(self._pkt_list, 1)
        splitter.addWidget(left)

        # Right: Decoded fields + Hex
        right = QFrame()
        right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 14, 14, 14)
        rl.setSpacing(10)

        rl.addWidget(QLabel("Ethernet / IEEE 802.1Q Header Fields"))
        self._fields_table = QTableWidget(0, 2)
        self._fields_table.setHorizontalHeaderLabels(["Field", "Value"])
        self._fields_table.verticalHeader().setVisible(False)
        self._fields_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._fields_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._fields_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        rl.addWidget(self._fields_table)

        rl.addWidget(QLabel("Tagging & Forwarding Decisions"))
        self._decisions_table = QTableWidget(0, 4)
        self._decisions_table.setHorizontalHeaderLabels(["Switch", "Port", "Action", "Reason"])
        self._decisions_table.verticalHeader().setVisible(False)
        self._decisions_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._decisions_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._decisions_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._decisions_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._decisions_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        rl.addWidget(self._decisions_table)

        rl.addWidget(QLabel("Raw Frame Bytes (Hex, FCS omitted)"))
        self._hex_view = QPlainTextEdit()
        self._hex_view.setReadOnly(True)
        self._hex_view.setFont(Fonts.mono(9))
        self._hex_view.setMaximumHeight(110)
        rl.addWidget(self._hex_view)

        splitter.addWidget(right)
        splitter.setSizes([280, 720])
        layout.addWidget(splitter, 1)

        self._results_cache = []
        self.refresh()

    def refresh(self) -> None:
        self._pkt_list.clear()
        self._results_cache = self.controller.adapter.backend.orchestrator.get_results()
        for r in self._results_cache:
            status = "DELIVERED" if r.delivered else "DROPPED"
            item = QListWidgetItem(f"{r.source_device} -> {r.dst_mac} | V{r.assigned_vlan or '-'} | {status}")
            self._pkt_list.addItem(item)
        if self._results_cache:
            self._pkt_list.setCurrentRow(len(self._results_cache) - 1)
        else:
            self._clear_details()

    def _clear_details(self) -> None:
        self._fields_table.setRowCount(0)
        self._decisions_table.setRowCount(0)
        self._hex_view.setPlainText("Run a packet simulation to inspect frame bytes.")

    def _on_packet_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._results_cache):
            self._clear_details()
            return
        res = self._results_cache[row]
        info = self.controller.adapter.inspect_frame_details(res.frame)

        rows = [
            ("Packet ID", res.packet_id),
            ("Source Device / Port", f"{res.source_device} -> {res.ingress_switch}:{res.ingress_port}"),
            ("Destination MAC", info["dst_mac"]),
            ("Source MAC", info["src_mac"]),
            ("EtherType", f"{info['ethertype']} ({info['ethertype_name']})"),
            ("Classified VLAN", str(res.assigned_vlan) if res.assigned_vlan is not None else "None"),
            ("Tagging Operations", ", ".join(f"{op['operation']}@{op['switch']}:{op['port']}(V{op['vlan']})" for op in res.tagging_operations) or "None"),
            ("Outcome", "DELIVERED" if res.delivered else f"DROPPED ({res.drop_reason})"),
            ("Frame Length", f"{info['total_length']} bytes (Payload {info['payload_length']} B)"),
        ]
        if info["tag"]:
            t = info["tag"]
            rows.insert(5, ("802.1Q Tag", f"TPID={t['tpid']}  TCI={t['tci']}  PCP={t['pcp']}  DEI={t['dei']}  VID={t['vid']}"))

        self._fields_table.setRowCount(len(rows))
        for i, (k, v) in enumerate(rows):
            self._fields_table.setItem(i, 0, QTableWidgetItem(k))
            self._fields_table.setItem(i, 1, QTableWidgetItem(v))

        self._decisions_table.setRowCount(len(res.forwarding_decisions))
        for i, d in enumerate(res.forwarding_decisions):
            self._decisions_table.setItem(i, 0, QTableWidgetItem(d.switch_id))
            self._decisions_table.setItem(i, 1, QTableWidgetItem(d.port_id))
            self._decisions_table.setItem(i, 2, QTableWidgetItem(d.action))
            self._decisions_table.setItem(i, 3, QTableWidgetItem(d.reason))

        self._hex_view.setPlainText(
            f"Hex:   {info['bytes']}\nASCII: {info['inner_payload_ascii']}"
        )
