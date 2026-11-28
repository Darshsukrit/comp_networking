"""Dialog for connecting two device ports with an access or trunk link."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QComboBox,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QWidget,
)

from vlanweaver.config import DeviceConfig, LinkConfig
from frontend.styles.palette import Colors


class LinkDialog(QDialog):
    """Create a logical link between two unconnected ports."""

    def __init__(
        self,
        devices: list[DeviceConfig],
        links: list[LinkConfig],
        preselected_a: str | None = None,
        preselected_b: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Connect Ports")
        self.setMinimumWidth(420)
        self._devices = {d.device_id: d for d in devices}
        self._used_ports = set()
        for l in links:
            self._used_ports.add((l.endpoint_a_device, l.endpoint_a_port))
            self._used_ports.add((l.endpoint_b_device, l.endpoint_b_port))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.dev_a = QComboBox()
        self.port_a = QComboBox()
        self.dev_b = QComboBox()
        self.port_b = QComboBox()
        self.link_type = QComboBox()
        self.link_type.addItem("Access Link", "access")
        self.link_type.addItem("Trunk Link (802.1Q)", "trunk")

        for d in devices:
            self.dev_a.addItem(f"{d.device_id} ({d.device_type})", d.device_id)
            self.dev_b.addItem(f"{d.device_id} ({d.device_type})", d.device_id)

        if preselected_a:
            idx = self.dev_a.findData(preselected_a)
            if idx >= 0:
                self.dev_a.setCurrentIndex(idx)
        if preselected_b:
            idx = self.dev_b.findData(preselected_b)
            if idx >= 0:
                self.dev_b.setCurrentIndex(idx)
        elif len(devices) > 1 and self.dev_b.currentIndex() == self.dev_a.currentIndex():
            self.dev_b.setCurrentIndex(1)

        self.dev_a.currentIndexChanged.connect(lambda: self._populate_ports(self.dev_a, self.port_a))
        self.dev_b.currentIndexChanged.connect(lambda: self._populate_ports(self.dev_b, self.port_b))
        self.port_a.currentIndexChanged.connect(self._infer_link_type)
        self.port_b.currentIndexChanged.connect(self._infer_link_type)

        form.addRow("Endpoint A Device", self.dev_a)
        form.addRow("Endpoint A Port", self.port_a)
        form.addRow("Endpoint B Device", self.dev_b)
        form.addRow("Endpoint B Port", self.port_b)
        form.addRow("Link Type", self.link_type)
        layout.addLayout(form)

        self._err = QLabel("")
        self._err.setStyleSheet(f"color: {Colors.RED}; font-size: 12px;")
        self._err.setWordWrap(True)
        layout.addWidget(self._err)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Create Link")
        ok.setObjectName("PrimaryButton")
        ok.clicked.connect(self._validate_and_accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        layout.addLayout(btns)

        self._populate_ports(self.dev_a, self.port_a)
        self._populate_ports(self.dev_b, self.port_b)
        self._infer_link_type()

    def _populate_ports(self, dev_combo: QComboBox, port_combo: QComboBox) -> None:
        port_combo.clear()
        did = dev_combo.currentData()
        dev = self._devices.get(did)
        if not dev:
            return
        for p in dev.ports:
            if (did, p.port_id) not in self._used_ports:
                detail = f"VLAN {p.access_vlan}" if p.port_type == "access" else f"Trunk {p.allowed_vlans}"
                port_combo.addItem(f"{p.port_id} ({detail})", (p.port_id, p.port_type))

    def _infer_link_type(self) -> None:
        pa = self.port_a.currentData()
        pb = self.port_b.currentData()
        if pa and pb and pa[1] == "trunk" and pb[1] == "trunk":
            self.link_type.setCurrentIndex(1)
        else:
            self.link_type.setCurrentIndex(0)

    def _validate_and_accept(self) -> None:
        if self.dev_a.currentData() == self.dev_b.currentData():
            self._err.setText("Cannot connect a device to itself.")
            return
        if not self.port_a.currentData() or not self.port_b.currentData():
            self._err.setText("Both devices must have an available unconnected port.")
            return
        self.accept()

    def values(self) -> tuple[str, str, str, str, str]:
        return (
            self.dev_a.currentData(),
            self.port_a.currentData()[0],
            self.dev_b.currentData(),
            self.port_b.currentData()[0],
            self.link_type.currentData(),
        )
