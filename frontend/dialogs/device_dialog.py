"""Dialog for adding a switch or end device."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QWidget,
)

from vlanweaver.models import MACAddress
from frontend.styles.palette import Colors


class DeviceDialog(QDialog):
    """Create a Switch or End Device with MAC validation."""

    def __init__(
        self,
        suggested_switch_mac: str,
        suggested_pc_mac: str,
        default_type: str = "switch",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Network Device")
        self.setMinimumWidth(380)
        self._sw_mac = suggested_switch_mac
        self._pc_mac = suggested_pc_mac

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.type_combo = QComboBox()
        self.type_combo.addItem("Layer 2 Switch", "switch")
        self.type_combo.addItem("End Device (PC / Host)", "end_device")
        idx = 0 if default_type == "switch" else 1
        self.type_combo.setCurrentIndex(idx)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)

        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("e.g. SW3 or PC9")

        self.mac_edit = QLineEdit(suggested_switch_mac if default_type == "switch" else suggested_pc_mac)
        self.mac_edit.setPlaceholderText("AA:BB:CC:DD:EE:FF")

        form.addRow("Device Type", self.type_combo)
        form.addRow("Device ID", self.id_edit)
        form.addRow("MAC Address", self.mac_edit)
        layout.addLayout(form)

        self._err = QLabel("")
        self._err.setStyleSheet(f"color: {Colors.RED}; font-size: 12px;")
        self._err.setWordWrap(True)
        layout.addWidget(self._err)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Create Device")
        ok.setObjectName("PrimaryButton")
        ok.clicked.connect(self._accept_validated)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        layout.addLayout(btns)

    def _on_type_changed(self) -> None:
        dt = self.type_combo.currentData()
        self.mac_edit.setText(self._sw_mac if dt == "switch" else self._pc_mac)

    def _accept_validated(self) -> None:
        did = self.id_edit.text().strip()
        mac = self.mac_edit.text().strip().upper()
        if not did:
            self._err.setText("Device ID is required.")
            return
        if not MACAddress.is_valid(mac):
            self._err.setText("Invalid MAC address. Format must be AA:BB:CC:DD:EE:FF.")
            return
        self.accept()

    def values(self) -> tuple[str, str, str]:
        return (
            self.id_edit.text().strip(),
            self.type_combo.currentData(),
            self.mac_edit.text().strip().upper(),
        )
