"""Workbench Overview view — real topology summary and quick-start actions."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QGridLayout,
)

from frontend.core.application_controller import ApplicationController
from frontend.styles.palette import Colors


class OverviewView(QWidget):
    """Engineering workbench landing view using real backend counts only."""

    navigate_requested = pyqtSignal(str)

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(20)

        # Header banner
        hero = QFrame()
        hero.setObjectName("Card")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(22, 20, 22, 20)
        hl.setSpacing(8)

        title = QLabel("VLANWeaver — IEEE 802.1Q Layer 2 Workbench")
        title.setObjectName("PageTitle")
        desc = QLabel(
            "Simulate Ethernet frame construction, IEEE 802.1Q VLAN tagging (TPID 0x8100), "
            "access/trunk port filtering, VLAN-aware MAC learning, and Wireshark-compatible PCAP export."
        )
        desc.setWordWrap(True)
        desc.setObjectName("MutedText")

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        demo_btn = QPushButton("Load Campus Demo (2 Switches, 8 PCs, 4 VLANs)")
        demo_btn.setObjectName("PrimaryButton")
        demo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        demo_btn.clicked.connect(self.controller.load_campus_demo)

        topo_btn = QPushButton("Open Topology Canvas")
        topo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        topo_btn.clicked.connect(lambda: self.navigate_requested.emit("topology"))

        sim_btn = QPushButton("Open Packet Simulator")
        sim_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sim_btn.clicked.connect(lambda: self.navigate_requested.emit("simulator"))

        new_btn = QPushButton("New Empty Network")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.clicked.connect(self.controller.new_empty_network)

        for b in (demo_btn, topo_btn, sim_btn, new_btn):
            btn_row.addWidget(b)
        btn_row.addStretch(1)

        hl.addWidget(title)
        hl.addWidget(desc)
        hl.addSpacing(4)
        hl.addLayout(btn_row)
        layout.addWidget(hero)

        # Real backend summary cards
        grid = QGridLayout()
        grid.setSpacing(14)
        self._cards: dict[str, QLabel] = {}
        card_defs = [
            ("switches", "Switches", "0"),
            ("end_devices", "End Devices", "0"),
            ("vlans", "Configured VLANs", "0"),
            ("links", "Active Links", "0"),
            ("sim_state", "Simulation State", "CREATED"),
            ("packets", "Packets Processed", "0"),
        ]
        for idx, (key, heading, initial) in enumerate(card_defs):
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            cl.setSpacing(4)
            h = QLabel(heading)
            h.setObjectName("MutedText")
            val = QLabel(initial)
            val.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {Colors.TEXT_PRIMARY};")
            cl.addWidget(h)
            cl.addWidget(val)
            self._cards[key] = val
            grid.addWidget(card, idx // 3, idx % 3)

        layout.addLayout(grid)

        # L2 Scope notice
        scope = QFrame()
        scope.setObjectName("BannerInfo")
        sl = QVBoxLayout(scope)
        sl.setContentsMargins(16, 12, 16, 12)
        sl.setSpacing(4)
        st = QLabel("Layer 2 Switching Boundary")
        st.setStyleSheet(f"font-weight: 600; color: {Colors.CYAN};")
        sd = QLabel(
            "VLANWeaver models Layer 2 IEEE 802.1Q switching and trunking only. "
            "Layer 3 inter-VLAN routing is out of scope — cross-VLAN traffic is isolated and dropped at Layer 2."
        )
        sd.setWordWrap(True)
        sd.setObjectName("MutedText")
        sl.addWidget(st)
        sl.addWidget(sd)
        layout.addWidget(scope)

        layout.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        cfg = self.controller.adapter.config
        sim = self.controller.adapter.get_simulation_state()
        sw_cnt = sum(1 for d in cfg.devices if d.device_type == "switch")
        pc_cnt = sum(1 for d in cfg.devices if d.device_type == "end_device")
        self._cards["switches"].setText(str(sw_cnt))
        self._cards["end_devices"].setText(str(pc_cnt))
        self._cards["vlans"].setText(str(len(cfg.vlans)))
        self._cards["links"].setText(str(len(cfg.links)))
        self._cards["sim_state"].setText(sim.get("state", "CREATED"))
        self._cards["packets"].setText(
            f"{sim.get('packets_processed', 0)} "
            f"({sim.get('packets_delivered', 0)} ok / {sim.get('packets_dropped', 0)} drop)"
        )
