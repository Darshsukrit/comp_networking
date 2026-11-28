"""Dialog for creating or editing a VLAN (VID 1-4094)."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QSpinBox,
    QLineEdit,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QWidget,
)

from frontend.styles.palette import Colors


class VLANDialog(QDialog):
    """Create or edit a VLAN definition."""

    def __init__(self, vid: int | None = None, name: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._editing = vid is not None
        self.setWindowTitle("Edit VLAN" if self._editing else "Create VLAN")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(10)

        self.vid_spin = QSpinBox()
        self.vid_spin.setRange(1, 4094)
        self.vid_spin.setValue(vid if vid is not None else 10)
        self.vid_spin.setEnabled(not self._editing)

        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("e.g. Sales, Engineering, Management")

        form.addRow("VLAN ID (1–4094)", self.vid_spin)
        form.addRow("VLAN Name", self.name_edit)
        layout.addLayout(form)

        note = QLabel("Note: VID 0 (priority-tagged) and VID 4095 (reserved) are not assignable.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(note)

        self._err = QLabel("")
        self._err.setStyleSheet(f"color: {Colors.RED}; font-size: 12px;")
        layout.addWidget(self._err)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Save VLAN" if self._editing else "Create VLAN")
        ok.setObjectName("PrimaryButton")
        ok.clicked.connect(self._validate_and_accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        layout.addLayout(btns)

    def _validate_and_accept(self) -> None:
        if not self.name_edit.text().strip():
            self._err.setText("VLAN name is required.")
            return
        self.accept()

    def values(self) -> tuple[int, str]:
        return self.vid_spin.value(), self.name_edit.text().strip()
