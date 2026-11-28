"""Custom QGraphicsObject node for Switches and End Devices on the topology canvas."""

from __future__ import annotations

from typing import Callable, Optional
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPainterPath
from PyQt6.QtWidgets import QGraphicsObject, QGraphicsItem, QStyleOptionGraphicsItem, QWidget

from vlanweaver.config import DeviceConfig
from frontend.styles.palette import Colors, vlan_color
from frontend.styles.typography import Fonts


class DeviceNodeItem(QGraphicsObject):
    """Precision-styled network device node with visible port attachment handles."""

    def __init__(
        self,
        device: DeviceConfig,
        on_moved: Optional[Callable[[str, float, float], None]] = None,
        on_clicked: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__()
        self.device = device
        self._on_moved = on_moved
        self._on_clicked = on_clicked
        self._hovered = False
        self._trace_highlight: Optional[str] = None  # "active", "delivered", "dropped", "flood"

        self._is_switch = device.device_type == "switch"
        self._w = 192.0 if self._is_switch else 170.0
        self._h = 84.0 if self._is_switch else 72.0

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setAcceptHoverEvents(True)
        self.setZValue(2)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def boundingRect(self) -> QRectF:
        return QRectF(-self._w / 2 - 8, -self._h / 2 - 8, self._w + 16, self._h + 16)

    def node_rect(self) -> QRectF:
        return QRectF(-self._w / 2, -self._h / 2, self._w, self._h)

    def anchor_point_toward(self, target_scene_pos: QPointF) -> QPointF:
        """Return the left or right port attachment point in scene coordinates."""
        center = self.scenePos()
        if target_scene_pos.x() >= center.x():
            return QPointF(center.x() + self._w / 2, center.y())
        return QPointF(center.x() - self._w / 2, center.y())

    def set_trace_highlight(self, state: Optional[str]) -> None:
        if self._trace_highlight != state:
            self._trace_highlight = state
            self.update()

    def hoverEnterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._on_clicked:
            self._on_clicked(self.device.device_id)
        super().mousePressEvent(event)

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged and self._on_moved:
            pos = self.pos()
            self._on_moved(self.device.device_id, pos.x(), pos.y())
        return super().itemChange(change, value)

    def _primary_vlan(self) -> Optional[int]:
        for p in self.device.ports:
            if p.port_type == "access" and p.access_vlan is not None:
                return p.access_vlan
        return None

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: Optional[QWidget] = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.node_rect()

        # Determine border color
        border_color = QColor(Colors.BORDER)
        border_width = 1.2
        if self._trace_highlight == "delivered":
            border_color = QColor(Colors.GREEN)
            border_width = 2.2
        elif self._trace_highlight == "dropped":
            border_color = QColor(Colors.RED)
            border_width = 2.2
        elif self._trace_highlight == "flood":
            border_color = QColor(Colors.AMBER)
            border_width = 2.2
        elif self._trace_highlight == "active":
            border_color = QColor(Colors.CYAN)
            border_width = 2.2
        elif self.isSelected():
            border_color = QColor(Colors.CYAN)
            border_width = 2.0
        elif self._hovered:
            border_color = QColor(Colors.BORDER_LIGHT)
            border_width = 1.5

        # Subtle outer glow when selected or highlighted
        if self.isSelected() or self._trace_highlight:
            glow_col = QColor(border_color)
            glow_col.setAlpha(45)
            painter.setPen(QPen(glow_col, 6.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), 10, 10)

        # Card body
        painter.setPen(QPen(border_color, border_width))
        painter.setBrush(QBrush(QColor(Colors.BG_SURFACE)))
        painter.drawRoundedRect(rect, 9, 9)

        # Left VLAN/Role accent bar
        pvid = self._primary_vlan()
        accent_hex = Colors.BLUE if self._is_switch else vlan_color(pvid)
        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, 9, 9)
        painter.save()
        painter.setClipPath(clip_path)
        painter.fillRect(QRectF(rect.left(), rect.top(), 4, rect.height()), QColor(accent_hex))
        painter.restore()

        # Icon badge
        badge_rect = QRectF(rect.left() + 14, rect.top() + 14, 30, 30)
        painter.setPen(QPen(QColor(Colors.BORDER_LIGHT), 1))
        painter.setBrush(QBrush(QColor(Colors.BG_SECONDARY)))
        painter.drawRoundedRect(badge_rect, 6, 6)
        self._draw_device_glyph(painter, badge_rect, accent_hex)

        # Title & MAC
        title_font = Fonts.ui(10, QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        painter.drawText(
            QRectF(rect.left() + 52, rect.top() + 12, rect.width() - 62, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.device.device_id,
        )

        mac_font = Fonts.mono(8)
        painter.setFont(mac_font)
        painter.setPen(QColor(Colors.TEXT_SECONDARY))
        painter.drawText(
            QRectF(rect.left() + 52, rect.top() + 29, rect.width() - 62, 15),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.device.mac_address,
        )

        # Bottom metadata row
        meta_font = Fonts.ui(8, QFont.Weight.Medium)
        painter.setFont(meta_font)
        if self._is_switch:
            trunk_cnt = sum(1 for p in self.device.ports if p.port_type == "trunk")
            access_cnt = sum(1 for p in self.device.ports if p.port_type == "access")
            meta_txt = f"Switch · {access_cnt} Access / {trunk_cnt} Trunk"
            painter.setPen(QColor(Colors.TEXT_MUTED))
            painter.drawText(
                QRectF(rect.left() + 14, rect.bottom() - 24, rect.width() - 24, 16),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                meta_txt,
            )
        else:
            vlan_txt = f"VLAN {pvid}" if pvid is not None else "No VLAN"
            painter.setPen(QColor(accent_hex))
            painter.drawText(
                QRectF(rect.left() + 14, rect.bottom() - 22, rect.width() - 24, 16),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"End Device · {vlan_txt}",
            )

        # Visible port attachment points (left & right)
        port_color = QColor(Colors.CYAN if (self.isSelected() or self._hovered) else Colors.BORDER_LIGHT)
        painter.setPen(QPen(QColor(Colors.BG_CANVAS), 1.5))
        painter.setBrush(QBrush(port_color))
        for px in (rect.left(), rect.right()):
            painter.drawEllipse(QPointF(px, 0), 4.2, 4.2)

    def _draw_device_glyph(self, painter: QPainter, rect: QRectF, color: str) -> None:
        painter.setPen(QPen(QColor(color), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = rect.center().x(), rect.center().y()
        if self._is_switch:
            painter.drawRoundedRect(QRectF(cx - 8, cy - 5, 16, 10), 2, 2)
            painter.drawLine(QPointF(cx - 5, cy - 1.5), QPointF(cx + 5, cy - 1.5))
            painter.drawLine(QPointF(cx - 3, cy + 2), QPointF(cx + 3, cy + 2))
        else:
            painter.drawRoundedRect(QRectF(cx - 7, cy - 6, 14, 9), 1.5, 1.5)
            painter.drawLine(QPointF(cx, cy + 3), QPointF(cx, cy + 6.5))
            painter.drawLine(QPointF(cx - 4, cy + 6.5), QPointF(cx + 4, cy + 6.5))
