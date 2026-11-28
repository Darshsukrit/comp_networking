"""Bottom status bar showing real backend topology and simulation counts."""

from __future__ import annotations

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from frontend.styles.palette import Colors


class StatusBar(QFrame):
    """Displays real-time backend status, counts, and operation messages."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(30)
        self.setStyleSheet(
            f"StatusBar {{ background-color: {Colors.BG_SURFACE}; border-top: 1px solid {Colors.BORDER}; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)

        self._message = QLabel("Ready")
        self._message.setStyleSheet(f"font-size: 12px; color: {Colors.TEXT_SECONDARY};")
        layout.addWidget(self._message, 1)

        self._counts = QLabel("Devices: 0 | Links: 0 | VLANs: 0")
        self._counts.setStyleSheet(f"font-size: 11px; color: {Colors.TEXT_MUTED};")
        layout.addWidget(self._counts)

        self._packets = QLabel("Packets: 0 (0 delivered / 0 dropped)")
        self._packets.setStyleSheet(f"font-size: 11px; color: {Colors.TEXT_MUTED};")
        layout.addWidget(self._packets)

    def set_message(self, text: str) -> None:
        self._message.setText(text)

    def update_counts(self, devices: int, links: int, vlans: int, sim_state: dict) -> None:
        self._counts.setText(f"Devices: {devices} | Links: {links} | VLANs: {vlans}")
        proc = sim_state.get("packets_processed", 0)
        deliv = sim_state.get("packets_delivered", 0)
        drop = sim_state.get("packets_dropped", 0)
        self._packets.setText(f"Packets: {proc} ({deliv} delivered / {drop} dropped)")
