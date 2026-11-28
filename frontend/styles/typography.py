"""Typography helpers for VLANWeaver.

Prefers Inter for UI text and JetBrains Mono / Cascadia Code / Consolas
for MAC addresses, hex dumps, EtherTypes, and tabular numbers.
"""

from __future__ import annotations

from PyQt6.QtGui import QFont, QFontDatabase


class Fonts:
    UI_FAMILY = "Inter"
    MONO_FAMILY = "Consolas"

    @classmethod
    def initialize(cls) -> None:
        """Select the best available installed UI and monospace fonts."""
        families = set(QFontDatabase.families())
        for candidate in ("Inter", "Segoe UI", "Roboto", "Arial"):
            if candidate in families:
                cls.UI_FAMILY = candidate
                break
        for mono in ("JetBrains Mono", "Cascadia Code", "Cascadia Mono", "Consolas", "Courier New"):
            if mono in families:
                cls.MONO_FAMILY = mono
                break

    @classmethod
    def ui(cls, size: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
        font = QFont(cls.UI_FAMILY, size)
        font.setWeight(weight)
        return font

    @classmethod
    def mono(cls, size: int = 9, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
        font = QFont(cls.MONO_FAMILY, size)
        font.setWeight(weight)
        return font
