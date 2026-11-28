"""Observable UI state container (decoupled from backend logical topology)."""

from __future__ import annotations

from typing import Optional
from PyQt6.QtCore import QObject, pyqtSignal

from vlanweaver.models import PacketResult


class UIState(QObject):
    """Stores presentation-only state: selection, canvas positions, trace playback."""

    selection_changed = pyqtSignal()
    playback_changed = pyqtSignal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.node_positions: dict[str, tuple[float, float]] = {}
        self.selected_device_id: Optional[str] = None
        self.selected_link_id: Optional[str] = None
        self.selected_vlan_id: Optional[int] = None
        self.selected_packet_id: Optional[str] = None

        # Trace playback state (over recorded PacketResult.processing_trace)
        self.active_result: Optional[PacketResult] = None
        self.playback_step: int = -1
        self.is_playing: bool = False

    def select_device(self, device_id: Optional[str]) -> None:
        self.selected_device_id = device_id
        self.selected_link_id = None
        self.selection_changed.emit()

    def select_link(self, link_id: Optional[str]) -> None:
        self.selected_link_id = link_id
        self.selected_device_id = None
        self.selection_changed.emit()

    def clear_selection(self) -> None:
        self.selected_device_id = None
        self.selected_link_id = None
        self.selection_changed.emit()

    def set_node_position(self, device_id: str, x: float, y: float) -> None:
        self.node_positions[device_id] = (x, y)

    def set_active_result(self, result: Optional[PacketResult]) -> None:
        self.active_result = result
        self.playback_step = 0 if (result and result.processing_trace) else -1
        self.is_playing = False
        if result:
            self.selected_packet_id = result.packet_id
        self.playback_changed.emit()

    def set_playback_step(self, step: int) -> None:
        if self.active_result is None or not self.active_result.processing_trace:
            self.playback_step = -1
        else:
            max_idx = len(self.active_result.processing_trace) - 1
            self.playback_step = max(0, min(step, max_idx))
        self.playback_changed.emit()

    def apply_campus_demo_layout(self) -> None:
        """Clean, balanced hierarchical layout for the 2-switch, 8-PC campus demo."""
        self.node_positions = {
            "SW1": (-210.0, 0.0),
            "SW2": (210.0, 0.0),
            "PC1": (-470.0, -195.0),
            "PC2": (-470.0, -65.0),
            "PC3": (-470.0, 65.0),
            "PC4": (-470.0, 195.0),
            "PC5": (470.0, -195.0),
            "PC6": (470.0, -65.0),
            "PC7": (470.0, 65.0),
            "PC8": (470.0, 195.0),
        }
