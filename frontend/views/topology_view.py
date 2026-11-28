"""Interactive Topology Canvas View — centerpiece QGraphicsView workspace."""

from __future__ import annotations

import math
from typing import Optional
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter, QColor, QPen
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QGraphicsView,
    QGraphicsScene,
    QLabel,
    QPushButton,
    QFrame,
    QTabWidget,
)

from frontend.core.application_controller import ApplicationController
from frontend.components.device_node import DeviceNodeItem
from frontend.components.connection_item import ConnectionItem
from frontend.components.device_palette import DevicePalette
from frontend.components.simulation_panel import SimulationPanel
from frontend.components.inspector_panel import InspectorPanel
from frontend.dialogs import DeviceDialog, PortDialog, LinkDialog, confirm_action
from frontend.styles.palette import Colors


class _TopologyGraphicsView(QGraphicsView):
    """Near-black QGraphicsView with subtle dot grid, wheel zoom, and pan."""

    def __init__(self, scene: QGraphicsScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setStyleSheet(f"QGraphicsView {{ background-color: {Colors.BG_CANVAS}; border: none; }}")

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor(Colors.BG_CANVAS))
        grid = 24
        left = int(math.floor(rect.left() / grid)) * grid
        top = int(math.floor(rect.top() / grid)) * grid
        painter.setPen(QPen(QColor(Colors.CANVAS_GRID), 1.4))
        points = []
        x = left
        while x < rect.right():
            y = top
            while y < rect.bottom():
                points.append(QPointF(x, y))
                y += grid
            x += grid
        if points:
            painter.drawPoints(points)

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)


class TopologyView(QWidget):
    """Interactive topology workspace with floating palette, inspector, and simulation panel."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._mode = "select"
        self._connect_source_id: Optional[str] = None
        self._node_items: dict[str, DeviceNodeItem] = {}
        self._link_items: dict[str, ConnectionItem] = {}

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Center canvas container
        canvas_wrap = QWidget()
        cl = QVBoxLayout(canvas_wrap)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)

        self._scene = QGraphicsScene(self)
        self._scene.setSceneRect(-1600, -1000, 3200, 2000)
        self._view = _TopologyGraphicsView(self._scene, canvas_wrap)
        cl.addWidget(self._view)

        # Floating left tool palette
        self._palette = DevicePalette(self._view)
        self._palette.move(16, 16)
        self._palette.mode_changed.connect(self._on_mode_changed)
        self._palette.add_switch_requested.connect(lambda: self._open_add_device("switch"))
        self._palette.add_device_requested.connect(lambda: self._open_add_device("end_device"))
        self._palette.zoom_in_requested.connect(lambda: self._view.scale(1.2, 1.2))
        self._palette.zoom_out_requested.connect(lambda: self._view.scale(1 / 1.2, 1 / 1.2))
        self._palette.fit_view_requested.connect(self.fit_to_view)

        # Floating mode/connect banner
        self._mode_banner = QLabel("", self._view)
        self._mode_banner.setStyleSheet(
            f"background-color: {Colors.BG_SURFACE}; color: {Colors.CYAN}; "
            f"border: 1px solid {Colors.CYAN_DIM}; border-radius: 6px; padding: 6px 12px; font-size: 12px;"
        )
        self._mode_banner.setVisible(False)
        self._mode_banner.move(76, 16)

        # Empty-state overlay
        self._empty_overlay = QFrame(self._view)
        self._empty_overlay.setObjectName("Card")
        eol = QVBoxLayout(self._empty_overlay)
        eol.setContentsMargins(24, 20, 24, 20)
        eol.setSpacing(10)
        eo_title = QLabel("No Topology Loaded")
        eo_title.setObjectName("SectionTitle")
        eo_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eo_sub = QLabel("Add switches and end devices from the left palette, or load the Campus Demo.")
        eo_sub.setWordWrap(True)
        eo_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eo_sub.setObjectName("MutedText")
        eo_btn = QPushButton("Load Campus Demo")
        eo_btn.setObjectName("PrimaryButton")
        eo_btn.clicked.connect(self.controller.load_campus_demo)
        eol.addWidget(eo_title)
        eol.addWidget(eo_sub)
        eol.addWidget(eo_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        self._empty_overlay.setFixedSize(320, 145)

        root.addWidget(canvas_wrap, 1)

        # Right tabbed dock: Simulation Panel + Inspector (maximizes canvas width)
        self._right_tabs = QTabWidget(self)
        self._right_tabs.setFixedWidth(356)
        self._sim_panel = SimulationPanel(self)
        self._sim_panel.setFixedWidth(350)
        self._sim_panel.run_packet_requested.connect(self.controller.run_packet_async)
        self._sim_panel.play_requested.connect(self.controller.start_playback)
        self._sim_panel.pause_requested.connect(self.controller.pause_playback)
        self._sim_panel.step_fwd_requested.connect(self.controller.step_forward)
        self._sim_panel.step_back_requested.connect(self.controller.step_backward)
        self._sim_panel.reset_playback_requested.connect(self.controller.stop_playback)
        self._sim_panel.step_selected.connect(self.controller.state.set_playback_step)

        self._inspector = InspectorPanel(self)
        self._inspector.setFixedWidth(350)
        self._inspector.add_port_requested.connect(self._open_add_port)
        self._inspector.connect_from_requested.connect(self._open_link_dialog)
        self._inspector.remove_device_requested.connect(self._confirm_remove_device)
        self._inspector.remove_link_requested.connect(self._confirm_remove_link)

        self._right_tabs.addTab(self._sim_panel, "Simulation")
        self._right_tabs.addTab(self._inspector, "Inspector")
        root.addWidget(self._right_tabs)

        self.controller.state.selection_changed.connect(self._refresh_inspector)
        self.controller.state.playback_changed.connect(self._refresh_playback)

        self.refresh()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        vw, vh = self._view.width(), self._view.height()
        self._empty_overlay.move((vw - self._empty_overlay.width()) // 2, (vh - self._empty_overlay.height()) // 2)

    def refresh(self) -> None:
        self._scene.clear()
        self._node_items.clear()
        self._link_items.clear()

        cfg = self.controller.adapter.config
        self._empty_overlay.setVisible(len(cfg.devices) == 0)

        # Compute deterministic fallback positions if missing
        sw_idx = 0
        pc_idx = 0
        for dev in cfg.devices:
            if dev.device_id not in self.controller.state.node_positions:
                if dev.device_type == "switch":
                    self.controller.state.set_node_position(dev.device_id, -160 + sw_idx * 320, 0)
                    sw_idx += 1
                else:
                    row = pc_idx % 4
                    col = pc_idx // 4
                    self.controller.state.set_node_position(dev.device_id, -420 + col * 840, -180 + row * 120)
                    pc_idx += 1

            node = DeviceNodeItem(
                dev,
                on_moved=self._on_node_moved,
                on_clicked=self._on_node_clicked,
            )
            x, y = self.controller.state.node_positions[dev.device_id]
            node.setPos(x, y)
            self._scene.addItem(node)
            self._node_items[dev.device_id] = node

        for link in cfg.links:
            na = self._node_items.get(link.endpoint_a_device)
            nb = self._node_items.get(link.endpoint_b_device)
            if not na or not nb:
                continue
            vlan_hint = None
            if link.link_type == "access":
                pa = self.controller.adapter.get_port_config(link.endpoint_a_device, link.endpoint_a_port)
                if pa and pa.access_vlan is not None:
                    vlan_hint = pa.access_vlan
            item = ConnectionItem(
                link,
                na,
                nb,
                vlan_hint=vlan_hint,
                on_clicked=self._on_link_clicked,
            )
            self._scene.addItem(item)
            self._link_items[link.link_id] = item

        self._sim_panel.refresh_devices(cfg)
        self._refresh_inspector()
        self._refresh_playback()

    def fit_to_view(self) -> None:
        if self._node_items:
            bounds = self._scene.itemsBoundingRect().adjusted(-80, -80, 80, 80)
            self._view.fitInView(bounds, Qt.AspectRatioMode.KeepAspectRatio)

    def _on_mode_changed(self, mode: str) -> None:
        self._mode = mode
        self._connect_source_id = None
        if mode == "connect":
            self._mode_banner.setText("Connect Mode: Click source device, then target device.")
            self._mode_banner.adjustSize()
            self._mode_banner.setVisible(True)
        else:
            self._mode_banner.setVisible(False)

    def _on_node_moved(self, device_id: str, x: float, y: float) -> None:
        self.controller.state.set_node_position(device_id, x, y)
        for conn in self._link_items.values():
            if conn.link.endpoint_a_device == device_id or conn.link.endpoint_b_device == device_id:
                conn.update_geometry()

    def _on_node_clicked(self, device_id: str) -> None:
        if self._mode == "connect":
            if self._connect_source_id is None:
                self._connect_source_id = device_id
                self._mode_banner.setText(f"Connect Mode: Source '{device_id}' selected — click target device.")
                self._mode_banner.adjustSize()
            elif self._connect_source_id != device_id:
                src = self._connect_source_id
                self._connect_source_id = None
                self._palette.set_mode("select")
                self._open_link_dialog(src, device_id)
            return
        self.controller.state.select_device(device_id)
        self._right_tabs.setCurrentWidget(self._inspector)

    def _on_link_clicked(self, link_id: str) -> None:
        self.controller.state.select_link(link_id)
        self._right_tabs.setCurrentWidget(self._inspector)

    def _refresh_inspector(self) -> None:
        did = self.controller.state.selected_device_id
        lid = self.controller.state.selected_link_id
        if did:
            dev = self.controller.adapter.get_device_config(did)
            if dev:
                self._inspector.show_device(dev)
                return
        if lid:
            for l in self.controller.adapter.config.links:
                if l.link_id == lid:
                    self._inspector.show_link(l)
                    return
        self._inspector.show_empty()

    def _refresh_playback(self) -> None:
        res = self.controller.state.active_result
        step = self.controller.state.playback_step
        playing = self.controller.state.is_playing
        self._sim_panel.update_trace(res, step, playing)

        # Reset all highlights
        for node in self._node_items.values():
            node.set_trace_highlight(None)
        for conn in self._link_items.values():
            conn.set_trace_active(False)

        if res and 0 <= step < len(res.processing_trace):
            cur = res.processing_trace[step]
            sw = cur.get("switch")
            act = cur.get("action")
            node = self._node_items.get(sw)
            if node:
                if act == "delivered":
                    node.set_trace_highlight("delivered")
                elif act == "dropped":
                    node.set_trace_highlight("dropped")
                elif act == "flood":
                    node.set_trace_highlight("flood")
                else:
                    node.set_trace_highlight("active")

            # Highlight link if stage is link_transmission
            if cur.get("stage") == "link_transmission":
                detail = cur.get("detail", "")
                for lid, conn in self._link_items.items():
                    if lid in detail:
                        col = Colors.AMBER if conn.link.link_type == "trunk" else Colors.CYAN
                        conn.set_trace_active(True, col)

    def _open_add_device(self, default_type: str) -> None:
        sw_mac = self.controller.adapter.suggest_next_mac("switch")
        pc_mac = self.controller.adapter.suggest_next_mac("end_device")
        dlg = DeviceDialog(sw_mac, pc_mac, default_type=default_type, parent=self)
        if dlg.exec():
            did, dtype, mac = dlg.values()
            self.controller.add_device(did, dtype, mac)

    def _open_add_port(self, device_id: str) -> None:
        vlans = self.controller.adapter.config.vlans
        dlg = PortDialog(device_id, vlans, parent=self)
        if dlg.exec():
            pid, ptype, access_vlan, allowed = dlg.values()
            self.controller.add_or_update_port(device_id, pid, ptype, access_vlan, allowed)

    def _open_link_dialog(self, dev_a: str, dev_b: Optional[str] = None) -> None:
        cfg = self.controller.adapter.config
        dlg = LinkDialog(cfg.devices, cfg.links, preselected_a=dev_a, preselected_b=dev_b, parent=self)
        if dlg.exec():
            da, pa, db, pb, ltype = dlg.values()
            self.controller.add_link(da, pa, db, pb, link_type=ltype)

    def _confirm_remove_device(self, device_id: str) -> None:
        if confirm_action(self, "Remove Device", f"Remove '{device_id}' and all its connected links?"):
            self.controller.remove_device(device_id)

    def _confirm_remove_link(self, link_id: str) -> None:
        if confirm_action(self, "Remove Link", f"Remove link '{link_id}'?"):
            self.controller.remove_link(link_id)
