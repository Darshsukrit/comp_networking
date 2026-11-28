"""Custom QGraphicsPathItem for Access and Trunk links on the topology canvas."""

from __future__ import annotations

from typing import Callable, Optional
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath, QBrush, QFont
from PyQt6.QtWidgets import QGraphicsPathItem, QGraphicsItem, QStyleOptionGraphicsItem, QWidget

from vlanweaver.config import LinkConfig
from frontend.styles.palette import Colors, vlan_color
from frontend.styles.typography import Fonts
from .device_node import DeviceNodeItem


class ConnectionItem(QGraphicsPathItem):
    """Smooth Bezier connection between two DeviceNodeItems with optional packet pulse."""

    def __init__(
        self,
        link: LinkConfig,
        node_a: DeviceNodeItem,
        node_b: DeviceNodeItem,
        vlan_hint: Optional[int] = None,
        on_clicked: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__()
        self.link = link
        self.node_a = node_a
        self.node_b = node_b
        self.vlan_hint = vlan_hint
        self._on_clicked = on_clicked
        self._hovered = False
        self._trace_active = False
        self._trace_color: Optional[str] = None
        self._mid_point = QPointF(0, 0)

        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setAcceptHoverEvents(True)
        self.setZValue(1)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_geometry()

    def update_geometry(self) -> None:
        p1 = self.node_a.anchor_point_toward(self.node_b.scenePos())
        p2 = self.node_b.anchor_point_toward(self.node_a.scenePos())
        dx = abs(p2.x() - p1.x()) * 0.45
        c1 = QPointF(p1.x() + (dx if p2.x() >= p1.x() else -dx), p1.y())
        c2 = QPointF(p2.x() - (dx if p2.x() >= p1.x() else -dx), p2.y())

        path = QPainterPath(p1)
        path.cubicTo(c1, c2, p2)
        self.setPath(path)
        self._mid_point = path.pointAtPercent(0.5)

    def set_trace_active(self, active: bool, color: Optional[str] = None) -> None:
        self._trace_active = active
        self._trace_color = color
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
            self._on_clicked(self.link.link_id)
        super().mousePressEvent(event)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: Optional[QWidget] = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_trunk = self.link.link_type == "trunk"

        if self._trace_active:
            line_col = QColor(self._trace_color or Colors.CYAN)
            width = 3.2
        elif self.isSelected():
            line_col = QColor(Colors.CYAN)
            width = 2.8
        elif is_trunk:
            line_col = QColor(Colors.AMBER)
            width = 2.4
        else:
            line_col = QColor(vlan_color(self.vlan_hint))
            if not self._hovered:
                line_col.setAlpha(185)
            width = 1.8

        if self._trace_active or self.isSelected():
            glow = QColor(line_col)
            glow.setAlpha(55)
            painter.setPen(QPen(glow, width + 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(self.path())

        pen = QPen(line_col, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPath(self.path())

        # Label pill for trunk links or selected links
        if is_trunk or self.isSelected() or self._hovered:
            label = "802.1Q TRUNK" if is_trunk else f"V{self.vlan_hint}" if self.vlan_hint else self.link.link_id
            font = Fonts.mono(7, QFont.Weight.DemiBold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(label) + 12
            pill = QRectF(self._mid_point.x() - tw / 2, self._mid_point.y() - 9, tw, 18)
            painter.setPen(QPen(line_col, 1.0))
            painter.setBrush(QBrush(QColor(Colors.BG_SURFACE)))
            painter.drawRoundedRect(pill, 5, 5)
            painter.setPen(QColor(Colors.TEXT_PRIMARY))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, label)

        # Packet pulse dot when trace is active on this link
        if self._trace_active:
            painter.setPen(QPen(QColor(Colors.BG_CANVAS), 1.5))
            painter.setBrush(QBrush(QColor(self._trace_color or Colors.CYAN)))
            painter.drawEllipse(self._mid_point, 5.5, 5.5)
