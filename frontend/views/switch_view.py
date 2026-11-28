"""Switches & Ports Management View."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QLabel,
    QPushButton,
    QFrame,
)

from frontend.core.application_controller import ApplicationController
from frontend.dialogs import DeviceDialog, PortDialog, LinkDialog, confirm_action


class SwitchView(QWidget):
    """Master-detail view for managing devices, access/trunk ports, and links."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("Switches & Ports")
        title.setObjectName("PageTitle")
        top.addWidget(title)
        top.addStretch(1)

        add_dev_btn = QPushButton("+ Add Device")
        add_dev_btn.setObjectName("PrimaryButton")
        add_dev_btn.clicked.connect(self._add_device)

        add_link_btn = QPushButton("+ Connect Ports")
        add_link_btn.clicked.connect(self._add_link)

        top.addWidget(add_dev_btn)
        top.addWidget(add_link_btn)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Device list
        left = QFrame()
        left.setObjectName("Card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.setSpacing(8)
        ll.addWidget(QLabel("Network Devices"))
        self._dev_list = QListWidget()
        self._dev_list.currentItemChanged.connect(self._on_device_selected)
        ll.addWidget(self._dev_list, 1)

        del_dev_btn = QPushButton("Remove Selected Device")
        del_dev_btn.setObjectName("DangerButton")
        del_dev_btn.clicked.connect(self._remove_device)
        ll.addWidget(del_dev_btn)
        splitter.addWidget(left)

        # Right: Port table
        right = QFrame()
        right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 14, 14, 14)
        rl.setSpacing(10)

        p_hdr = QHBoxLayout()
        self._dev_title = QLabel("Select a device")
        self._dev_title.setObjectName("SectionTitle")
        p_hdr.addWidget(self._dev_title)
        p_hdr.addStretch(1)

        add_port_btn = QPushButton("+ Add Port")
        add_port_btn.setObjectName("PrimaryButton")
        add_port_btn.clicked.connect(self._add_port)

        edit_port_btn = QPushButton("Edit Port")
        edit_port_btn.clicked.connect(self._edit_port)

        del_port_btn = QPushButton("Remove Port")
        del_port_btn.setObjectName("DangerButton")
        del_port_btn.clicked.connect(self._remove_port)

        p_hdr.addWidget(add_port_btn)
        p_hdr.addWidget(edit_port_btn)
        p_hdr.addWidget(del_port_btn)
        rl.addLayout(p_hdr)

        self._port_table = QTableWidget(0, 4)
        self._port_table.setHorizontalHeaderLabels(["Port ID", "Mode", "VLAN / Allowed VLANs", "Connected To"])
        self._port_table.verticalHeader().setVisible(False)
        self._port_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._port_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._port_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._port_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._port_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._port_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        rl.addWidget(self._port_table, 1)

        splitter.addWidget(right)
        splitter.setSizes([280, 720])
        layout.addWidget(splitter, 1)

        self.refresh()

    def refresh(self) -> None:
        current = self._selected_device_id()
        self._dev_list.clear()
        for d in self.controller.adapter.config.devices:
            tag = "SW" if d.device_type == "switch" else "PC"
            item = QListWidgetItem(f"[{tag}] {d.device_id}  ({d.mac_address})")
            item.setData(Qt.ItemDataRole.UserRole, d.device_id)
            self._dev_list.addItem(item)
            if d.device_id == current:
                self._dev_list.setCurrentItem(item)
        if self._dev_list.currentRow() < 0 and self._dev_list.count() > 0:
            self._dev_list.setCurrentRow(0)
        self._populate_ports()

    def _selected_device_id(self) -> str | None:
        item = self._dev_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_device_selected(self) -> None:
        self._populate_ports()

    def _populate_ports(self) -> None:
        did = self._selected_device_id()
        self._port_table.setRowCount(0)
        if not did:
            self._dev_title.setText("Select a device")
            return
        dev = self.controller.adapter.get_device_config(did)
        if not dev:
            return
        self._dev_title.setText(f"{dev.device_id} ({dev.device_type}) — {dev.mac_address}")

        # Build link lookup
        peer_map: dict[str, str] = {}
        for l in self.controller.adapter.config.links:
            if l.endpoint_a_device == did:
                peer_map[l.endpoint_a_port] = f"{l.endpoint_b_device}:{l.endpoint_b_port} ({l.link_type})"
            elif l.endpoint_b_device == did:
                peer_map[l.endpoint_b_port] = f"{l.endpoint_a_device}:{l.endpoint_a_port} ({l.link_type})"

        self._port_table.setRowCount(len(dev.ports))
        for row, p in enumerate(dev.ports):
            pid_item = QTableWidgetItem(p.port_id)
            pid_item.setData(Qt.ItemDataRole.UserRole, p.port_id)
            self._port_table.setItem(row, 0, pid_item)
            self._port_table.setItem(row, 1, QTableWidgetItem(p.port_type.upper()))
            vlan_desc = f"Access VLAN {p.access_vlan}" if p.port_type == "access" else f"Allowed: {p.allowed_vlans}"
            self._port_table.setItem(row, 2, QTableWidgetItem(vlan_desc))
            self._port_table.setItem(row, 3, QTableWidgetItem(peer_map.get(p.port_id, "Unconnected")))

    def _add_device(self) -> None:
        dlg = DeviceDialog(
            self.controller.adapter.suggest_next_mac("switch"),
            self.controller.adapter.suggest_next_mac("end_device"),
            parent=self,
        )
        if dlg.exec():
            did, dtype, mac = dlg.values()
            self.controller.add_device(did, dtype, mac)

    def _remove_device(self) -> None:
        did = self._selected_device_id()
        if did and confirm_action(self, "Remove Device", f"Remove device '{did}' and all its ports/links?"):
            self.controller.remove_device(did)

    def _add_port(self) -> None:
        did = self._selected_device_id()
        if not did:
            return
        dlg = PortDialog(did, self.controller.adapter.config.vlans, parent=self)
        if dlg.exec():
            pid, ptype, avlan, allowed = dlg.values()
            self.controller.add_or_update_port(did, pid, ptype, avlan, allowed)

    def _edit_port(self) -> None:
        did = self._selected_device_id()
        row = self._port_table.currentRow()
        if not did or row < 0:
            return
        pid = self._port_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        port_cfg = self.controller.adapter.get_port_config(did, pid)
        if not port_cfg:
            return
        dlg = PortDialog(did, self.controller.adapter.config.vlans, existing=port_cfg, parent=self)
        if dlg.exec():
            _, ptype, avlan, allowed = dlg.values()
            self.controller.add_or_update_port(did, pid, ptype, avlan, allowed)

    def _remove_port(self) -> None:
        did = self._selected_device_id()
        row = self._port_table.currentRow()
        if not did or row < 0:
            return
        pid = self._port_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        if confirm_action(self, "Remove Port", f"Remove port {did}:{pid}?"):
            self.controller.remove_port(did, pid)

    def _add_link(self) -> None:
        cfg = self.controller.adapter.config
        dlg = LinkDialog(cfg.devices, cfg.links, preselected_a=self._selected_device_id(), parent=self)
        if dlg.exec():
            da, pa, db, pb, ltype = dlg.values()
            self.controller.add_link(da, pa, db, pb, link_type=ltype)
