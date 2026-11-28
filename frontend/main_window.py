"""Main application window for VLANWeaver."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QStackedWidget,
    QFileDialog,
    QMessageBox,
    QFrame,
    QLabel,
    QPushButton,
)

from frontend.core.application_controller import ApplicationController
from frontend.components import Sidebar, HeaderBar, StatusBar
from frontend.views import (
    OverviewView,
    TopologyView,
    VLANView,
    SwitchView,
    SimulatorView,
    MACTableView,
    PacketInspectorView,
    PCAPView,
)


PAGE_TITLES = {
    "overview": "Workbench Overview",
    "topology": "Topology Canvas",
    "vlans": "VLAN Management",
    "switches": "Switches & Ports",
    "simulator": "Packet Simulator",
    "mac_table": "MAC Address Table",
    "inspector": "Packet & 802.1Q Inspector",
    "pcap": "PCAP Capture & Export",
}


class MainWindow(QMainWindow):
    """Primary desktop shell for VLANWeaver."""

    def __init__(self, load_demo_on_start: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("VLANWeaver — IEEE 802.1Q Layer 2 Workbench")
        self.resize(1420, 880)
        self.setMinimumSize(1120, 700)

        self.controller = ApplicationController(self)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar(self)
        root.addWidget(self.sidebar)

        right_col = QWidget()
        rl = QVBoxLayout(right_col)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)

        self.header = HeaderBar(self)
        rl.addWidget(self.header)

        # Inline dismissible error banner
        self._error_banner = QFrame()
        self._error_banner.setObjectName("BannerError")
        self._error_banner.setVisible(False)
        ebl = QHBoxLayout(self._error_banner)
        ebl.setContentsMargins(14, 8, 14, 8)
        self._error_text = QLabel("")
        self._error_text.setWordWrap(True)
        dismiss_btn = QPushButton("Dismiss")
        dismiss_btn.clicked.connect(lambda: self._error_banner.setVisible(False))
        ebl.addWidget(self._error_text, 1)
        ebl.addWidget(dismiss_btn)
        rl.addWidget(self._error_banner)

        self.stack = QStackedWidget()
        self.views = {
            "overview": OverviewView(self.controller, self),
            "topology": TopologyView(self.controller, self),
            "vlans": VLANView(self.controller, self),
            "switches": SwitchView(self.controller, self),
            "simulator": SimulatorView(self.controller, self),
            "mac_table": MACTableView(self.controller, self),
            "inspector": PacketInspectorView(self.controller, self),
            "pcap": PCAPView(self.controller, self),
        }
        for v in self.views.values():
            self.stack.addWidget(v)
        rl.addWidget(self.stack, 1)

        self.status_bar = StatusBar(self)
        rl.addWidget(self.status_bar)
        root.addWidget(right_col, 1)

        # Wire navigation & header
        self.sidebar.page_selected.connect(self.navigate_to)
        self.sidebar.load_demo_requested.connect(self.controller.load_campus_demo)
        self.views["overview"].navigate_requested.connect(self.navigate_to)

        self.header.open_file_requested.connect(self._open_json)
        self.header.save_file_requested.connect(self._save_json)
        self.header.validate_requested.connect(self.controller.validate_topology)
        self.header.start_sim_requested.connect(self.controller.start_simulation)
        self.header.stop_sim_requested.connect(self.controller.stop_simulation)
        self.header.reset_sim_requested.connect(self.controller.reset_simulation)

        # Wire controller signals
        self.controller.topology_changed.connect(self._refresh_all)
        self.controller.simulation_changed.connect(self._refresh_sim_state)
        self.controller.packet_processed.connect(self._on_packet_processed)
        self.controller.error_occurred.connect(self._show_error)
        self.controller.status_message.connect(self.status_bar.set_message)

        if load_demo_on_start:
            self.controller.load_campus_demo()
        else:
            self._refresh_all()
            self._refresh_sim_state()

        self.navigate_to("topology")

    def navigate_to(self, key: str) -> None:
        if key not in self.views:
            return
        self._error_banner.setVisible(False)
        self.sidebar.set_active(key)
        self.header.set_page_title(PAGE_TITLES.get(key, key.title()))
        self.stack.setCurrentWidget(self.views[key])
        if key == "topology":
            self.views["topology"].fit_to_view()

    def _refresh_all(self) -> None:
        for key in ("overview", "topology", "vlans", "switches", "simulator", "mac_table", "inspector"):
            self.views[key].refresh()
        self._refresh_sim_state()

    def _refresh_sim_state(self) -> None:
        sim = self.controller.adapter.get_simulation_state()
        cfg = self.controller.adapter.config
        self.header.update_simulation_state(sim.get("state", "CREATED"))
        self.status_bar.update_counts(len(cfg.devices), len(cfg.links), len(cfg.vlans), sim)
        self.views["overview"].refresh()
        self.views["mac_table"].refresh()
        if self.controller.state.active_result is None:
            self.views["simulator"].display_result(None)
            self.views["inspector"].refresh()

    def _on_packet_processed(self, result) -> None:
        self.views["simulator"].display_result(result)
        self.views["mac_table"].refresh()
        self.views["inspector"].refresh()

    def _show_error(self, message: str) -> None:
        self._error_text.setText(message)
        self._error_banner.setVisible(True)
        self.status_bar.set_message(f"Error: {message.splitlines()[0]}")

    def closeEvent(self, event) -> None:
        self.controller.shutdown()
        super().closeEvent(event)

    def _open_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open Network Configuration", "", "JSON Files (*.json)")
        if path:
            self.controller.open_network_file(path)

    def _save_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Network Configuration", "network.json", "JSON Files (*.json)")
        if path:
            self.controller.save_network_file(path)
