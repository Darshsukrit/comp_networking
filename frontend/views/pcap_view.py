"""PCAP Export & Independent Verification View."""

from __future__ import annotations

import os
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QCheckBox,
    QFileDialog,
    QFrame,
    QPlainTextEdit,
)

from frontend.core.application_controller import ApplicationController
from frontend.styles.typography import Fonts


class PCAPView(QWidget):
    """Export Wireshark-compatible libpcap files and run backend verification."""

    def __init__(self, controller: ApplicationController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._last_exported_path: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("PCAP Capture & Export")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(12)

        path_row = QHBoxLayout()
        self._path_edit = QLineEdit(os.path.join("evidence", "pcap", "frontend_capture.pcap"))
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse)
        path_row.addWidget(QLabel("Output File:"))
        path_row.addWidget(self._path_edit, 1)
        path_row.addWidget(browse_btn)
        cl.addLayout(path_row)

        opts_row = QHBoxLayout()
        self._inc_tagged = QCheckBox("Include VLAN-tagged frames (802.1Q)")
        self._inc_tagged.setChecked(True)
        self._inc_untagged = QCheckBox("Include untagged frames")
        self._inc_untagged.setChecked(True)
        opts_row.addWidget(self._inc_tagged)
        opts_row.addWidget(self._inc_untagged)
        opts_row.addStretch(1)
        cl.addLayout(opts_row)

        act_row = QHBoxLayout()
        export_btn = QPushButton("Export && Verify PCAP")
        export_btn.setObjectName("PrimaryButton")
        export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        export_btn.clicked.connect(self._export)

        self._open_btn = QPushButton("Open in Default App")
        self._open_btn.setEnabled(False)
        self._open_btn.clicked.connect(self._open_exported)

        act_row.addWidget(export_btn)
        act_row.addWidget(self._open_btn)
        act_row.addStretch(1)
        cl.addLayout(act_row)
        layout.addWidget(card)

        self._report = QPlainTextEdit()
        self._report.setReadOnly(True)
        self._report.setFont(Fonts.mono(9))
        self._report.setPlainText("Export a PCAP file to view structural verification and Scapy read-back results.")
        layout.addWidget(self._report, 1)

        self.controller.pcap_exported.connect(self._on_exported)

    def _browse(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save PCAP Capture", self._path_edit.text(), "PCAP Files (*.pcap)"
        )
        if path:
            if not path.lower().endswith(".pcap"):
                path += ".pcap"
            self._path_edit.setText(path)

    def _export(self) -> None:
        path = self._path_edit.text().strip()
        self.controller.export_pcap_async(
            path=path,
            include_tagged=self._inc_tagged.isChecked(),
            include_untagged=self._inc_untagged.isChecked(),
        )

    def _on_exported(self, data: dict) -> None:
        exp = data.get("export", {})
        ver = data.get("verification", {})
        scapy_list = data.get("scapy_summary", [])
        self._last_exported_path = exp.get("file_path")
        self._open_btn.setEnabled(bool(self._last_exported_path and os.path.isfile(self._last_exported_path)))

        lines = [
            "=== PCAP Export Summary ===",
            f"File Path:         {exp.get('file_path')}",
            f"Format:            {exp.get('format')} ({exp.get('link_type')})",
            f"Packet Count:      {exp.get('packet_count')}",
            f"VLAN-Tagged:       {exp.get('vlan_tagged_frames', 0)}",
            f"Empty Capture:     {exp.get('empty_capture', False)}",
            "",
            "=== Independent Structural Verification (verify_pcap) ===",
        ]
        for k, v in ver.items():
            lines.append(f"{k}: {v}")
        lines.append("")
        lines.append("=== Scapy rdpcap() Read-Back Summary ===")
        if scapy_list:
            for idx, s in enumerate(scapy_list, 1):
                lines.append(f"  [{idx}] {s}")
        else:
            lines.append("  (0 packets in capture)")
        self._report.setPlainText("\n".join(lines))

    def _open_exported(self) -> None:
        if self._last_exported_path and os.path.isfile(self._last_exported_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self._last_exported_path)))
