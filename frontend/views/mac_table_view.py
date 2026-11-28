"""MAC Address Table View — per-switch VLAN-aware forwarding database."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)

from frontend.core.application_controller import ApplicationController


class MACTableView(QWidget):
    """Displays real learned (MAC, VLAN) -> Port entries from backend switches."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("VLAN-Aware MAC Address Table")
        title.setObjectName("PageTitle")
        top.addWidget(title)
        top.addStretch(1)

        self._switch_filter = QComboBox()
        self._switch_filter.currentIndexChanged.connect(self._populate_table)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter by MAC, VLAN, or Port...")
        self._search.setFixedWidth(240)
        self._search.textChanged.connect(self._populate_table)

        top.addWidget(QLabel("Switch:"))
        top.addWidget(self._switch_filter)
        top.addWidget(self._search)
        layout.addLayout(top)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["Switch", "MAC Address", "VLAN ID", "Learned Port", "Learned Seq"])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self._table, 1)

        self.refresh()

    def refresh(self) -> None:
        prev = self._switch_filter.currentData()
        self._switch_filter.blockSignals(True)
        self._switch_filter.clear()
        self._switch_filter.addItem("All Switches", None)
        for d in self.controller.adapter.config.devices:
            if d.device_type == "switch":
                self._switch_filter.addItem(d.device_id, d.device_id)
        if prev:
            idx = self._switch_filter.findData(prev)
            if idx >= 0:
                self._switch_filter.setCurrentIndex(idx)
        self._switch_filter.blockSignals(False)
        self._populate_table()

    def _populate_table(self) -> None:
        selected_sw = self._switch_filter.currentData()
        query = self._search.text().strip().lower()
        all_tables = self.controller.adapter.get_all_mac_tables()

        rows = []
        for sw_id, entries in all_tables.items():
            if selected_sw and sw_id != selected_sw:
                continue
            for key, info in entries.items():
                mac, vid = key.split("@", 1) if "@" in key else (key, "-")
                port = info.get("port", "-")
                seq = str(info.get("learned_at", "-"))
                if query and query not in f"{sw_id} {mac} {vid} {port}".lower():
                    continue
                rows.append((sw_id, mac, vid, port, seq))

        self._table.setRowCount(len(rows))
        for r, (sw_id, mac, vid, port, seq) in enumerate(rows):
            self._table.setItem(r, 0, QTableWidgetItem(sw_id))
            self._table.setItem(r, 1, QTableWidgetItem(mac))
            self._table.setItem(r, 2, QTableWidgetItem(vid))
            self._table.setItem(r, 3, QTableWidgetItem(port))
            self._table.setItem(r, 4, QTableWidgetItem(seq))
