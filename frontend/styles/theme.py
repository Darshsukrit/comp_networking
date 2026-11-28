"""Centralized QSS stylesheet for VLANWeaver."""

from __future__ import annotations

from .palette import Colors
from .typography import Fonts


def build_stylesheet() -> str:
    """Return the application-wide QSS theme string."""
    ui = Fonts.UI_FAMILY
    mono = Fonts.MONO_FAMILY
    return f"""
    QMainWindow, QDialog {{
        background-color: {Colors.BG_MAIN};
        color: {Colors.TEXT_PRIMARY};
        font-family: "{ui}", "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {Colors.TEXT_PRIMARY};
        font-family: "{ui}", "Segoe UI", sans-serif;
    }}

    /* Frames & Cards */
    QFrame#Card, QFrame#Surface {{
        background-color: {Colors.BG_SURFACE};
        border: 1px solid {Colors.BORDER};
        border-radius: 8px;
    }}

    QFrame#ElevatedCard {{
        background-color: {Colors.BG_SECONDARY};
        border: 1px solid {Colors.BORDER};
        border-radius: 8px;
    }}

    QFrame#BannerError {{
        background-color: rgba(239, 68, 68, 0.12);
        border: 1px solid {Colors.RED};
        border-radius: 6px;
    }}

    QFrame#BannerInfo {{
        background-color: rgba(0, 212, 255, 0.08);
        border: 1px solid {Colors.CYAN_DIM};
        border-radius: 6px;
    }}

    /* Labels */
    QLabel#PageTitle {{
        font-size: 18px;
        font-weight: 600;
        color: {Colors.TEXT_PRIMARY};
    }}

    QLabel#SectionTitle {{
        font-size: 13px;
        font-weight: 600;
        color: {Colors.TEXT_PRIMARY};
        letter-spacing: 0.3px;
    }}

    QLabel#MutedText {{
        color: {Colors.TEXT_SECONDARY};
        font-size: 12px;
    }}

    QLabel#MonoText {{
        font-family: "{mono}", "Consolas", monospace;
        font-size: 12px;
        color: {Colors.TEXT_PRIMARY};
    }}

    /* Buttons */
    QPushButton {{
        background-color: {Colors.BG_SECONDARY};
        color: {Colors.TEXT_PRIMARY};
        border: 1px solid {Colors.BORDER};
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: 500;
        min-height: 28px;
    }}

    QPushButton:hover {{
        background-color: {Colors.BG_TERTIARY};
        border-color: {Colors.BORDER_LIGHT};
    }}

    QPushButton:pressed {{
        background-color: {Colors.BG_SURFACE};
    }}

    QPushButton:disabled {{
        color: {Colors.TEXT_MUTED};
        background-color: {Colors.BG_SURFACE};
        border-color: {Colors.BORDER};
    }}

    QPushButton#PrimaryButton {{
        background-color: rgba(0, 212, 255, 0.14);
        color: {Colors.CYAN};
        border: 1px solid {Colors.CYAN_DIM};
        font-weight: 600;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: rgba(0, 212, 255, 0.22);
        border-color: {Colors.CYAN};
    }}

    QPushButton#SuccessButton {{
        background-color: rgba(16, 185, 129, 0.14);
        color: {Colors.GREEN};
        border: 1px solid rgba(16, 185, 129, 0.5);
        font-weight: 600;
    }}

    QPushButton#SuccessButton:hover {{
        background-color: rgba(16, 185, 129, 0.24);
        border-color: {Colors.GREEN};
    }}

    QPushButton#DangerButton {{
        background-color: rgba(239, 68, 68, 0.12);
        color: {Colors.RED};
        border: 1px solid rgba(239, 68, 68, 0.45);
    }}

    QPushButton#DangerButton:hover {{
        background-color: rgba(239, 68, 68, 0.22);
        border-color: {Colors.RED};
    }}

    QToolButton {{
        background-color: {Colors.BG_SECONDARY};
        color: {Colors.TEXT_PRIMARY};
        border: 1px solid {Colors.BORDER};
        border-radius: 6px;
        padding: 4px;
    }}

    QToolButton:hover {{
        background-color: {Colors.BG_TERTIARY};
        border-color: {Colors.BORDER_LIGHT};
    }}

    QToolButton:disabled {{
        background-color: {Colors.BG_SURFACE};
        border-color: {Colors.BORDER};
    }}

    /* Inputs */
    QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
        background-color: {Colors.BG_CANVAS};
        color: {Colors.TEXT_PRIMARY};
        border: 1px solid {Colors.BORDER};
        border-radius: 6px;
        padding: 5px 10px;
        selection-background-color: {Colors.CYAN_DIM};
    }}

    QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border-color: {Colors.CYAN};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {Colors.BG_SECONDARY};
        color: {Colors.TEXT_PRIMARY};
        border: 1px solid {Colors.BORDER_LIGHT};
        selection-background-color: {Colors.BG_TERTIARY};
        selection-color: {Colors.CYAN};
    }}

    /* Tables */
    QTableWidget, QTreeWidget, QListWidget {{
        background-color: {Colors.BG_SURFACE};
        alternate-background-color: {Colors.BG_SECONDARY};
        color: {Colors.TEXT_PRIMARY};
        border: 1px solid {Colors.BORDER};
        border-radius: 6px;
        gridline-color: {Colors.BORDER};
        outline: none;
    }}

    QTableWidget::item, QTreeWidget::item, QListWidget::item {{
        padding: 6px 8px;
        border-bottom: 1px solid {Colors.BORDER};
    }}

    QTableWidget::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {{
        background-color: rgba(0, 212, 255, 0.14);
        color: {Colors.TEXT_PRIMARY};
    }}

    QHeaderView::section {{
        background-color: {Colors.BG_SECONDARY};
        color: {Colors.TEXT_SECONDARY};
        border: none;
        border-bottom: 1px solid {Colors.BORDER};
        border-right: 1px solid {Colors.BORDER};
        padding: 7px 10px;
        font-weight: 600;
        font-size: 11px;
        text-transform: uppercase;
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid {Colors.BORDER};
        background-color: {Colors.BG_SURFACE};
        border-radius: 6px;
    }}

    QTabBar::tab {{
        background-color: {Colors.BG_MAIN};
        color: {Colors.TEXT_SECONDARY};
        border: 1px solid {Colors.BORDER};
        border-bottom: none;
        padding: 7px 16px;
        margin-right: 2px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        font-weight: 500;
    }}

    QTabBar::tab:selected {{
        background-color: {Colors.BG_SURFACE};
        color: {Colors.CYAN};
        border-color: {Colors.BORDER};
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: {Colors.BG_MAIN};
        width: 8px;
        margin: 0px;
    }}

    QScrollBar::handle:vertical {{
        background: {Colors.BORDER_LIGHT};
        min-height: 24px;
        border-radius: 4px;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: {Colors.BG_MAIN};
        height: 8px;
        margin: 0px;
    }}

    QScrollBar::handle:horizontal {{
        background: {Colors.BORDER_LIGHT};
        min-width: 24px;
        border-radius: 4px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QSplitter::handle {{
        background-color: {Colors.BORDER};
    }}

    QToolTip {{
        background-color: {Colors.BG_SECONDARY};
        color: {Colors.TEXT_PRIMARY};
        border: 1px solid {Colors.BORDER_LIGHT};
        padding: 4px 8px;
        border-radius: 4px;
    }}
    """
