"""Confirmation dialog for destructive actions."""

from __future__ import annotations

from PyQt6.QtWidgets import QMessageBox, QWidget


def confirm_action(parent: QWidget | None, title: str, message: str) -> bool:
    """Prompt the user to confirm a destructive action."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    return box.exec() == QMessageBox.StandardButton.Yes
