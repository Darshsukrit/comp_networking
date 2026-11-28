"""Application Controller — coordinates UI actions, background worker, and signals."""

from __future__ import annotations

from typing import Any, Callable, Optional
from PyQt6.QtCore import QObject, QThread, pyqtSignal, QTimer

from vlanweaver.exceptions import VLANWeaverError
from vlanweaver.models import PacketResult

from .backend_adapter import BackendAdapter
from .ui_state import UIState


class _WorkerThread(QThread):
    """Executes a single backend task off the GUI thread."""

    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn: Callable[[], Any], parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            res = self._fn()
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class ApplicationController(QObject):
    """Central coordinator between views, UIState, and BackendAdapter."""

    topology_changed = pyqtSignal()
    simulation_changed = pyqtSignal()
    packet_processed = pyqtSignal(object)   # PacketResult
    pcap_exported = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    status_message = pyqtSignal(str)
    busy_changed = pyqtSignal(bool)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.adapter = BackendAdapter()
        self.state = UIState(self)
        self._active_worker: Optional[_WorkerThread] = None

        self._playback_timer = QTimer(self)
        self._playback_timer.setInterval(750)
        self._playback_timer.timeout.connect(self._on_playback_tick)

    def is_busy(self) -> bool:
        return self._active_worker is not None and self._active_worker.isRunning()

    def _reject_if_busy(self) -> bool:
        if self.is_busy():
            self.error_occurred.emit("Another backend operation is currently running")
            return True
        return False

    def shutdown(self) -> None:
        """Stop playback timer and wait for any active background worker on close."""
        self._playback_timer.stop()
        self.state.is_playing = False
        if self._active_worker is not None and self._active_worker.isRunning():
            self._active_worker.wait(3000)

    # ------------------------------------------------------------------
    # Presets & Persistence
    # ------------------------------------------------------------------

    def load_campus_demo(self) -> None:
        if self._reject_if_busy():
            return
        try:
            self.stop_playback()
            self.adapter.load_campus_demo()
            self.state.apply_campus_demo_layout()
            self.state.clear_selection()
            self.state.set_active_result(None)
            self.topology_changed.emit()
            self.simulation_changed.emit()
            self.status_message.emit("Loaded Campus Demo topology (2 switches, 8 end devices, 4 VLANs)")
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))

    def new_empty_network(self) -> None:
        if self._reject_if_busy():
            return
        self.stop_playback()
        self.adapter.new_empty_network()
        self.state.node_positions.clear()
        self.state.clear_selection()
        self.state.set_active_result(None)
        self.topology_changed.emit()
        self.simulation_changed.emit()
        self.status_message.emit("Created new empty network")

    def open_network_file(self, path: str) -> None:
        if self._reject_if_busy():
            return
        try:
            self.stop_playback()
            self.adapter.load_network_file(path)
            self.state.node_positions.clear()
            self.state.clear_selection()
            self.state.set_active_result(None)
            self.topology_changed.emit()
            self.simulation_changed.emit()
            self.status_message.emit(f"Loaded network from {path}")
        except Exception as exc:
            self.error_occurred.emit(f"Failed to open network file: {exc}")

    def save_network_file(self, path: str) -> None:
        try:
            self.adapter.save_network_file(path)
            self.status_message.emit(f"Saved network configuration to {path}")
        except Exception as exc:
            self.error_occurred.emit(f"Failed to save network file: {exc}")

    # ------------------------------------------------------------------
    # Topology / VLAN / Port CRUD
    # ------------------------------------------------------------------

    def _after_topology_edit(self, message: str) -> None:
        self.stop_playback()
        self.state.set_active_result(None)
        self.topology_changed.emit()
        self.simulation_changed.emit()
        self.status_message.emit(message)

    def add_vlan(self, vid: int, name: str) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.add_vlan(vid, name)
            self._after_topology_edit(f"Added VLAN {vid} ({name})")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def update_vlan(self, vid: int, name: str) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.update_vlan(vid, name)
            self._after_topology_edit(f"Updated VLAN {vid}")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def remove_vlan(self, vid: int) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.remove_vlan(vid)
            self._after_topology_edit(f"Removed VLAN {vid}")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def add_device(self, device_id: str, device_type: str, mac_address: str, pos: Optional[tuple[float, float]] = None) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.add_device(device_id, device_type, mac_address)
            if pos is not None:
                self.state.set_node_position(device_id, pos[0], pos[1])
            self._after_topology_edit(f"Added {device_type} '{device_id}'")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def remove_device(self, device_id: str) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.remove_device(device_id)
            self.state.node_positions.pop(device_id, None)
            if self.state.selected_device_id == device_id:
                self.state.clear_selection()
            self._after_topology_edit(f"Removed device '{device_id}'")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def add_or_update_port(
        self,
        device_id: str,
        port_id: str,
        port_type: str,
        access_vlan: Optional[int],
        allowed_vlans: Optional[list[int]],
    ) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.add_or_update_port(device_id, port_id, port_type, access_vlan, allowed_vlans)
            self._after_topology_edit(f"Configured {device_id}:{port_id} ({port_type})")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def remove_port(self, device_id: str, port_id: str) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.remove_port(device_id, port_id)
            self._after_topology_edit(f"Removed port {device_id}:{port_id}")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def add_link(
        self,
        dev_a: str,
        port_a: str,
        dev_b: str,
        port_b: str,
        link_type: Optional[str] = None,
    ) -> bool:
        if self._reject_if_busy():
            return False
        try:
            lid = self.adapter.add_link(dev_a, port_a, dev_b, port_b, link_type=link_type)
            self._after_topology_edit(f"Connected {dev_a}:{port_a} <-> {dev_b}:{port_b} ({lid})")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def remove_link(self, link_id: str) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.remove_link(link_id)
            if self.state.selected_link_id == link_id:
                self.state.clear_selection()
            self._after_topology_edit(f"Removed link '{link_id}'")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    # ------------------------------------------------------------------
    # Simulation Lifecycle
    # ------------------------------------------------------------------

    def validate_topology(self) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.sync_to_simulation()
            self.simulation_changed.emit()
            self.status_message.emit("Topology validated successfully — simulation READY")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            self.simulation_changed.emit()
            return False

    def start_simulation(self) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.adapter.start_simulation()
            self.simulation_changed.emit()
            self.status_message.emit("Simulation RUNNING")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def stop_simulation(self) -> bool:
        if self._reject_if_busy():
            return False
        try:
            self.stop_playback()
            self.adapter.stop_simulation()
            self.simulation_changed.emit()
            self.status_message.emit("Simulation STOPPED")
            return True
        except VLANWeaverError as exc:
            self.error_occurred.emit(str(exc))
            return False

    def reset_simulation(self) -> None:
        if self._reject_if_busy():
            return
        self.stop_playback()
        self.adapter.reset_simulation()
        self.state.set_active_result(None)
        self.simulation_changed.emit()
        self.status_message.emit("Simulation reset (MAC tables and history cleared)")

    # ------------------------------------------------------------------
    # Async Packet Processing & PCAP Export
    # ------------------------------------------------------------------

    def run_packet_async(
        self,
        source_device: str,
        source_port: str,
        dst_mac: str,
        ethertype: int = 0x0800,
        payload: bytes = b"VLANWeaver-Frame",
        auto_play_trace: bool = False,
    ) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            self.error_occurred.emit("Another backend operation is currently running")
            return

        self.busy_changed.emit(True)

        def _task() -> PacketResult:
            return self.adapter.process_packet(
                source_device=source_device,
                source_port=source_port,
                dst_mac=dst_mac,
                ethertype=ethertype,
                payload=payload,
            )

        worker = _WorkerThread(_task, self)
        worker.finished_ok.connect(lambda res: self._on_packet_done(res, auto_play_trace))
        worker.failed.connect(self._on_worker_error)
        worker.finished.connect(self._clear_worker)
        worker.finished.connect(worker.deleteLater)
        self._active_worker = worker
        worker.start()

    def _on_packet_done(self, result: PacketResult, auto_play: bool) -> None:
        self.state.set_active_result(result)
        self.packet_processed.emit(result)
        self.simulation_changed.emit()
        outcome = "DELIVERED" if result.delivered else f"DROPPED ({result.drop_reason})"
        self.status_message.emit(f"Packet {result.source_device} -> {result.dst_mac}: {outcome}")
        if auto_play and result.processing_trace:
            self.start_playback()

    def export_pcap_async(
        self,
        path: str,
        include_tagged: bool = True,
        include_untagged: bool = True,
    ) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            self.error_occurred.emit("Another backend operation is currently running")
            return

        self.busy_changed.emit(True)

        def _task() -> dict:
            return self.adapter.export_pcap(path, include_tagged, include_untagged)

        worker = _WorkerThread(_task, self)
        worker.finished_ok.connect(self._on_pcap_done)
        worker.failed.connect(self._on_worker_error)
        worker.finished.connect(self._clear_worker)
        worker.finished.connect(worker.deleteLater)
        self._active_worker = worker
        worker.start()

    def _on_pcap_done(self, report: dict) -> None:
        self.pcap_exported.emit(report)
        count = report["export"].get("packet_count", 0)
        self.status_message.emit(f"Exported {count} packet(s) to {report['export']['file_path']}")

    def _on_worker_error(self, message: str) -> None:
        self.error_occurred.emit(message)
        self.status_message.emit(f"Operation failed: {message}")

    def _clear_worker(self) -> None:
        self.busy_changed.emit(False)
        self._active_worker = None

    # ------------------------------------------------------------------
    # Trace Playback Controls (over recorded backend trace)
    # ------------------------------------------------------------------

    def start_playback(self) -> None:
        if not self.state.active_result or not self.state.active_result.processing_trace:
            return
        if self.state.playback_step >= len(self.state.active_result.processing_trace) - 1:
            self.state.set_playback_step(0)
        self.state.is_playing = True
        self.state.playback_changed.emit()
        self._playback_timer.start()

    def pause_playback(self) -> None:
        self._playback_timer.stop()
        self.state.is_playing = False
        self.state.playback_changed.emit()

    def stop_playback(self) -> None:
        self._playback_timer.stop()
        self.state.is_playing = False
        if self.state.active_result and self.state.active_result.processing_trace:
            self.state.set_playback_step(0)
        else:
            self.state.playback_changed.emit()

    def step_forward(self) -> None:
        self._playback_timer.stop()
        self.state.is_playing = False
        self.state.set_playback_step(self.state.playback_step + 1)

    def step_backward(self) -> None:
        self._playback_timer.stop()
        self.state.is_playing = False
        self.state.set_playback_step(self.state.playback_step - 1)

    def _on_playback_tick(self) -> None:
        res = self.state.active_result
        if not res or not res.processing_trace:
            self.pause_playback()
            return
        if self.state.playback_step < len(res.processing_trace) - 1:
            self.state.set_playback_step(self.state.playback_step + 1)
        else:
            self.pause_playback()
