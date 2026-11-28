"""Dialog for adding or editing an Access or Trunk port."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QWidget,
)
from PyQt6.QtCore import Qt

from vlanweaver.config import VLANConfig, PortConfig
from frontend.styles.palette import Colors


class PortDialog(QDialog):
    """Configure an Access or Trunk port on a device."""

    def __init__(
        self,
        device_id: str,
        vlans: list[VLANConfig],
        existing: PortConfig | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._editing = existing is not None
        self.setWindowTitle(f"{'Edit' if self._editing else 'Add'} Port on {device_id}")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.port_id_edit = QLineEdit(existing.port_id if existing else "")
        self.port_id_edit.setPlaceholderText("e.g. Port1, Trunk1")
        self.port_id_edit.setEnabled(not self._editing)

        self.type_combo = QComboBox()
        self.type_combo.addItem("Access Port (untagged)", "access")
        self.type_combo.addItem("Trunk Port (802.1Q tagged)", "trunk")
        if existing and existing.port_type == "trunk":
            self.type_combo.setCurrentIndex(1)
        self.type_combo.currentIndexChanged.connect(self._toggle_mode)

        self.access_combo = QComboBox()
        for v in vlans:
            self.access_combo.addItem(f"VLAN {v.vid} — {v.name}", v.vid)
        if existing and existing.access_vlan is not None:
            idx = self.access_combo.findData(existing.access_vlan)
            if idx >= 0:
                self.access_combo.setCurrentIndex(idx)

        self.trunk_list = QListWidget()
        self.trunk_list.setMaximumHeight(130)
        allowed_set = set(existing.allowed_vlans) if existing else set()
        for v in vlans:
            item = QListWidgetItem(f"VLAN {v.vid} — {v.name}")
            item.setData(Qt.ItemDataRole.UserRole, v.vid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if v.vid in allowed_set else Qt.CheckState.Unchecked)
            self.trunk_list.addItem(item)

        form.addRow("Port ID", self.port_id_edit)
        form.addRow("Port Mode", self.type_combo)
        self._access_label = QLabel("Access VLAN")
        self._trunk_label = QLabel("Allowed VLANs")
        form.addRow(self._access_label, self.access_combo)
        form.addRow(self._trunk_label, self.trunk_list)
        layout.addLayout(form)

        self._err = QLabel("")
        self._err.setStyleSheet(f"color: {Colors.RED}; font-size: 12px;")
        layout.addWidget(self._err)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Save Port")
        ok.setObjectName("PrimaryButton")
        ok.clicked.connect(self._validate_and_accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        layout.addLayout(btns)

        self._toggle_mode()

    def _toggle_mode(self) -> None:
        is_access = self.type_combo.currentData() == "access"
        self._access_label.setVisible(is_access)
        self.access_combo.setVisible(is_access)
        self._trunk_label.setVisible(not is_access)
        self.trunk_list.setVisible(not is_access)

    def _validate_and_accept(self) -> None:
        if not self.port_id_edit.text().strip():
            self._err.setText("Port ID is required.")
            return
        if self.type_combo.currentData() == "access":
            if self.access_combo.currentData() is None:
                self._err.setText("Create at least one VLAN first, then assign it to this access port.")
                return
        else:
            if not self._selected_allowed_vlans():
                self._err.setText("Select at least one allowed VLAN for a trunk port.")
                return
        self.accept()

    def _selected_allowed_vlans(self) -> list[int]:
        vids = []
        for i in range(self.trunk_list.count()):
            item = self.trunk_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                vids.append(int(item.data(Qt.ItemDataRole.UserRole)))
        return vids

    def values(self) -> tuple[str, str, int | None, list[int]]:
        pt = self.type_combo.currentData()
        if pt == "access":
            return self.port_id_edit.text().strip(), pt, self.access_combo.currentData(), []
        return self.port_id_edit.text().strip(), pt, None, self._selected_allowed_vlans()
