"""Custom QPainter vector icon factory for VLANWeaver (zero emoji icons)."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QIcon, QPainter, QPen, QPixmap, QColor, QPolygonF

from frontend.styles.palette import Colors


def make_icon(name: str, color: str = Colors.TEXT_SECONDARY, size: int = 18) -> QIcon:
    """Render a crisp vector QIcon at 2x DPR for sharp HiDPI display."""
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(scale, scale)

    pen = QPen(QColor(color), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "overview":
        p.drawRoundedRect(QRectF(2.5, 2.5, 5.5, 5.5), 1.2, 1.2)
        p.drawRoundedRect(QRectF(10, 2.5, 5.5, 5.5), 1.2, 1.2)
        p.drawRoundedRect(QRectF(2.5, 10, 5.5, 5.5), 1.2, 1.2)
        p.drawRoundedRect(QRectF(10, 10, 5.5, 5.5), 1.2, 1.2)
    elif name == "topology":
        p.drawEllipse(QPointF(9, 4), 2, 2)
        p.drawEllipse(QPointF(4, 14), 2, 2)
        p.drawEllipse(QPointF(14, 14), 2, 2)
        p.drawLine(QPointF(7.8, 5.7), QPointF(5.2, 12.3))
        p.drawLine(QPointF(10.2, 5.7), QPointF(12.8, 12.3))
        p.drawLine(QPointF(6, 14), QPointF(12, 14))
    elif name == "vlan":
        p.drawRoundedRect(QRectF(2.5, 3.5, 13, 4.5), 1.5, 1.5)
        p.drawRoundedRect(QRectF(2.5, 10, 13, 4.5), 1.5, 1.5)
        p.drawLine(QPointF(5.5, 5.75), QPointF(7.5, 5.75))
        p.drawLine(QPointF(5.5, 12.25), QPointF(9.5, 12.25))
    elif name == "switch":
        p.drawRoundedRect(QRectF(2, 5, 14, 8), 1.8, 1.8)
        p.drawLine(QPointF(5, 8), QPointF(13, 8))
        p.drawLine(QPointF(7, 10.5), QPointF(11, 10.5))
        p.drawPoint(QPointF(4.5, 10.5))
    elif name == "end_device":
        p.drawRoundedRect(QRectF(3, 3, 12, 8.5), 1.5, 1.5)
        p.drawLine(QPointF(9, 11.5), QPointF(9, 14.5))
        p.drawLine(QPointF(5.5, 14.5), QPointF(12.5, 14.5))
    elif name == "simulator":
        poly = QPolygonF([QPointF(5, 3.5), QPointF(14.5, 9), QPointF(5, 14.5)])
        p.drawPolygon(poly)
    elif name == "mac":
        p.drawRoundedRect(QRectF(2.5, 3, 13, 12), 1.5, 1.5)
        p.drawLine(QPointF(2.5, 7), QPointF(15.5, 7))
        p.drawLine(QPointF(7.5, 7), QPointF(7.5, 15))
        p.drawLine(QPointF(2.5, 11), QPointF(15.5, 11))
    elif name == "inspector":
        p.drawEllipse(QPointF(8, 8), 4.8, 4.8)
        p.drawLine(QPointF(11.6, 11.6), QPointF(15.2, 15.2))
    elif name == "pcap":
        p.drawRoundedRect(QRectF(3.5, 2.5, 11, 13), 1.5, 1.5)
        p.drawLine(QPointF(9, 6), QPointF(9, 11.5))
        p.drawLine(QPointF(6.5, 9.2), QPointF(9, 11.8))
        p.drawLine(QPointF(11.5, 9.2), QPointF(9, 11.8))
    elif name == "select":
        poly = QPolygonF([QPointF(4, 3), QPointF(4, 13.5), QPointF(7.5, 10.5), QPointF(10, 15), QPointF(11.8, 14), QPointF(9.3, 9.6), QPointF(13.5, 9.2)])
        p.drawPolygon(poly)
    elif name == "connect":
        p.drawEllipse(QPointF(4.5, 13.5), 2, 2)
        p.drawEllipse(QPointF(13.5, 4.5), 2, 2)
        p.drawLine(QPointF(6, 12), QPointF(12, 6))
    elif name == "zoom_in":
        p.drawEllipse(QPointF(8, 8), 4.8, 4.8)
        p.drawLine(QPointF(11.6, 11.6), QPointF(15, 15))
        p.drawLine(QPointF(6, 8), QPointF(10, 8))
        p.drawLine(QPointF(8, 6), QPointF(8, 10))
    elif name == "zoom_out":
        p.drawEllipse(QPointF(8, 8), 4.8, 4.8)
        p.drawLine(QPointF(11.6, 11.6), QPointF(15, 15))
        p.drawLine(QPointF(6, 8), QPointF(10, 8))
    elif name == "fit":
        p.drawLine(QPointF(3, 6), QPointF(3, 3))
        p.drawLine(QPointF(3, 3), QPointF(6, 3))
        p.drawLine(QPointF(12, 3), QPointF(15, 3))
        p.drawLine(QPointF(15, 3), QPointF(15, 6))
        p.drawLine(QPointF(3, 12), QPointF(3, 15))
        p.drawLine(QPointF(3, 15), QPointF(6, 15))
        p.drawLine(QPointF(12, 15), QPointF(15, 15))
        p.drawLine(QPointF(15, 15), QPointF(15, 12))
    elif name == "play":
        p.drawPolygon(QPolygonF([QPointF(5.5, 4), QPointF(14, 9), QPointF(5.5, 14)]))
    elif name == "pause":
        p.drawLine(QPointF(6.5, 4.5), QPointF(6.5, 13.5))
        p.drawLine(QPointF(11.5, 4.5), QPointF(11.5, 13.5))
    elif name == "step_fwd":
        p.drawPolygon(QPolygonF([QPointF(4, 4.5), QPointF(10.5, 9), QPointF(4, 13.5)]))
        p.drawLine(QPointF(13.5, 4.5), QPointF(13.5, 13.5))
    elif name == "step_back":
        p.drawPolygon(QPolygonF([QPointF(14, 4.5), QPointF(7.5, 9), QPointF(14, 13.5)]))
        p.drawLine(QPointF(4.5, 4.5), QPointF(4.5, 13.5))
    elif name == "reset":
        p.drawArc(QRectF(3.5, 3.5, 11, 11), 45 * 16, 270 * 16)
        p.drawLine(QPointF(12.8, 3.5), QPointF(14.5, 6.2))
        p.drawLine(QPointF(14.5, 6.2), QPointF(11.5, 6.6))
    elif name == "trash":
        p.drawLine(QPointF(4, 5), QPointF(14, 5))
        p.drawLine(QPointF(7, 3), QPointF(11, 3))
        p.drawRoundedRect(QRectF(5, 5, 8, 10), 1, 1)

    p.end()
    return QIcon(pm)
