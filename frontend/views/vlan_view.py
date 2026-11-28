"""VLAN Management View — create, edit, remove VLANs and inspect port membership."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFrame,
)

from frontend.core.application_controller import ApplicationController
from frontend.dialogs import VLANDialog, confirm_action
from frontend.styles.palette import Colors, vlan_color


class VLANView(QWidget):
    """Manage 802.1Q VLANs (VID 1-4094) and view member ports."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        top = QHBoxLayout()
        title = QLabel("IEEE 802.1Q VLAN Management")
        title.setObjectName("PageTitle")
        top.addWidget(title)
        top.addStretch(1)

        add_btn = QPushButton("+ Create VLAN")
        add_btn.setObjectName("PrimaryButton")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._create_vlan)

        edit_btn = QPushButton("Edit Selected")
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(self._edit_selected)

        del_btn = QPushButton("Delete Selected")
        del_btn.setObjectName("DangerButton")
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(self._delete_selected)

        top.addWidget(add_btn)
        top.addWidget(edit_btn)
        top.addWidget(del_btn)
        layout.addLayout(top)

        # 802.1Q Tag Reference Bar
        ref = QFrame()
        ref.setObjectName("BannerInfo")
        rl = QHBoxLayout(ref)
        rl.setContentsMargins(14, 10, 14, 10)
        ref_lbl = QLabel(
            "802.1Q Header: TPID 0x8100 (16-bit) | TCI = PCP (3-bit) + DEI (1-bit) + VID (12-bit, 1–4094). "
            "VID 0 = priority-tagged, VID 4095 = reserved. Native VLAN is not implemented."
        )
        ref_lbl.setWordWrap(True)
        ref_lbl.setObjectName("MutedText")
        rl.addWidget(ref_lbl)
        layout.addWidget(ref)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["VID", "Name", "Color", "Member Ports (Access & Trunk)"])
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._table, 1)

        self.refresh()

    def refresh(self) -> None:
        cfg = self.controller.adapter.config
        self._table.setRowCount(len(cfg.vlans))
        for row, v in enumerate(sorted(cfg.vlans, key=lambda x: x.vid)):
            vid_item = QTableWidgetItem(str(v.vid))
            vid_item.setData(Qt.ItemDataRole.UserRole, v.vid)
            self._table.setItem(row, 0, vid_item)
            self._table.setItem(row, 1, QTableWidgetItem(v.name))

            col_item = QTableWidgetItem(vlan_color(v.vid))
            col_item.setForeground(QColor(vlan_color(v.vid)))
            self._table.setItem(row, 2, col_item)

            members = []
            for dev in cfg.devices:
                for p in dev.ports:
                    if p.port_type == "access" and p.access_vlan == v.vid:
                        members.append(f"{dev.device_id}:{p.port_id} (access)")
                    elif p.port_type == "trunk" and v.vid in p.allowed_vlans:
                        members.append(f"{dev.device_id}:{p.port_id} (trunk)")
            self._table.setItem(row, 3, QTableWidgetItem(", ".join(members) if members else "No ports assigned"))

    def _selected_vid(self) -> int | None:
        row = self._table.currentRow()
        if row < 0:
            return None
        item = self._table.item(row, 0)
        return int(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _create_vlan(self) -> None:
        dlg = VLANDialog(parent=self)
        if dlg.exec():
            vid, name = dlg.values()
            self.controller.add_vlan(vid, name)

    def _edit_selected(self) -> None:
        vid = self._selected_vid()
        if vid is None:
            return
        cur_name = next((v.name for v in self.controller.adapter.config.vlans if v.vid == vid), "")
        dlg = VLANDialog(vid=vid, name=cur_name, parent=self)
        if dlg.exec():
            _, new_name = dlg.values()
            self.controller.update_vlan(vid, new_name)

    def _delete_selected(self) -> None:
        vid = self._selected_vid()
        if vid is None:
            return
        if confirm_action(self, "Delete VLAN", f"Delete VLAN {vid}? Assigned ports will lose this VLAN binding."):
            self.controller.remove_vlan(vid)
