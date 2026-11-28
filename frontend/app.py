"""PyQt6 application bootstrap for VLANWeaver."""

from __future__ import annotations

import sys
from PyQt6.QtWidgets import QApplication

from frontend.styles.typography import Fonts
from frontend.styles.theme import build_stylesheet
from frontend.main_window import MainWindow


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("VLANWeaver")
    app.setOrganizationName("VLANWeaver")
    Fonts.initialize()
    app.setFont(Fonts.ui(10))
    app.setStyleSheet(build_stylesheet())
    return app


def main() -> int:
    app = create_app()
    win = MainWindow(load_demo_on_start=True)
    win.show()
    return app.exec()
