"""Color palette and VLAN color tokens for VLANWeaver.

Design Direction: Premium Network Operations x Visual Workflow Editor.
Deep graphite backgrounds, dark charcoal surfaces, subtle borders,
and restrained electric cyan / semantic accents.
"""

from __future__ import annotations


class Colors:
    # Surfaces
    BG_MAIN = "#0D1016"          # Deep graphite window background
    BG_SURFACE = "#141821"       # Dark charcoal primary cards/panels
    BG_SECONDARY = "#1A202C"     # Elevated / secondary surface
    BG_TERTIARY = "#212938"      # Hover / subtle active fill
    BG_CANVAS = "#080A0E"        # Near-black topology canvas
    CANVAS_GRID = "#1C2331"      # Subtle dot grid

    # Accents
    CYAN = "#00D4FF"             # Primary electric cyan accent
    CYAN_DIM = "#0E7490"         # Muted cyan for borders/subtle states
    CYAN_GLOW = "rgba(0, 212, 255, 0.16)"
    BLUE = "#3B82F6"             # Restrained secondary blue

    # Semantic status
    GREEN = "#10B981"            # Successful delivery / RUNNING
    GREEN_BG = "rgba(16, 185, 129, 0.14)"
    AMBER = "#F59E0B"            # Warning / flooding / trunk
    AMBER_BG = "rgba(245, 158, 11, 0.14)"
    RED = "#EF4444"              # Drop / error
    RED_BG = "rgba(239, 68, 68, 0.14)"

    # Text
    TEXT_PRIMARY = "#F1F5F9"     # Soft white
    TEXT_SECONDARY = "#94A3B8"   # Muted grey
    TEXT_MUTED = "#64748B"       # Subtle label grey

    # Borders
    BORDER = "#262F40"           # Low-contrast hairline border
    BORDER_LIGHT = "#334155"     # Hover / focus border


# Deterministic VLAN identity colors (high-legibility on dark surfaces)
_VLAN_PALETTE = [
    "#00D4FF",  # Cyan
    "#10B981",  # Emerald
    "#F59E0B",  # Amber
    "#A855F7",  # Violet
    "#3B82F6",  # Blue
    "#EC4899",  # Pink
    "#14B8A6",  # Teal
    "#F97316",  # Orange
]

_FIXED_VLAN_COLORS = {
    1: "#64748B",
    10: "#00D4FF",
    20: "#10B981",
    30: "#F59E0B",
    40: "#A855F7",
}


def vlan_color(vid: int | None) -> str:
    """Return a consistent hex color for a VLAN ID."""
    if vid is None:
        return Colors.TEXT_MUTED
    if vid in _FIXED_VLAN_COLORS:
        return _FIXED_VLAN_COLORS[vid]
    return _VLAN_PALETTE[vid % len(_VLAN_PALETTE)]
