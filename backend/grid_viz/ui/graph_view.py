"""High-performance topology canvas with LOD, spatial culling, pan/zoom."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt, QRectF, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QWheelEvent
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from grid_viz.engine.graph import GridGraph
from grid_viz.layout.layout_engine import LayoutResult
from grid_viz.parser.psse_parser import BusRecord, EdgeRecord
from grid_viz.ui.spatial_index import Segment, SpatialGrid


class EdgeLayer(QGraphicsItem):
    """Paints edges with viewport culling via spatial grid."""

    def __init__(self, parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemUsesExtendedStyleOption, True)
        self.setZValue(-1)
        self._segments: list[Segment] = []
        self._edge_types: list[str] = []
        self._grid = SpatialGrid()
        self._highlight_index: int | None = None
        self._bounds = QPointF(0, 0)

    def set_edges(
        self,
        edges: list[EdgeRecord],
        positions: dict[int, tuple[float, float]],
    ) -> None:
        segments: list[Segment] = []
        types: list[str] = []
        xs: list[float] = []
        ys: list[float] = []

        for idx, edge in enumerate(edges):
            if edge.source not in positions or edge.target not in positions:
                continue
            x1, y1 = positions[edge.source]
            x2, y2 = positions[edge.target]
            segments.append(Segment(x1, y1, x2, y2, len(segments)))
            types.append(edge.edge_type)
            xs.extend([x1, x2])
            ys.extend([y1, y2])

        self._segments = segments
        self._edge_types = types
        self._grid.build(segments)

        if xs:
            pad = 50.0
            self._bounds = QPointF(max(xs) - min(xs) + pad, max(ys) - min(ys) + pad)
        self.prepareGeometryChange()

    def boundingRect(self):
        if not self._segments:
            return self.childrenBoundingRect()
        min_x = min(min(s.x1, s.x2) for s in self._segments)
        max_x = max(max(s.x1, s.x2) for s in self._segments)
        min_y = min(min(s.y1, s.y2) for s in self._segments)
        max_y = max(max(s.y1, s.y2) for s in self._segments)
        from PySide6.QtCore import QRectF

        return QRectF(min_x - 10, min_y - 10, max_x - min_x + 20, max_y - min_y + 20)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        if not self._segments:
            return

        exposed = option.exposedRect
        min_x, min_y = exposed.left(), exposed.top()
        max_x, max_y = exposed.right(), exposed.bottom()
        visible_indices = self._grid.query_rect(min_x, min_y, max_x, max_y)

        lod = option.levelOfDetailFromTransform(painter.worldTransform())
        draw_transformers = lod > 0.15

        branch_pen = QPen(QColor(100, 150, 200, 40), 0)
        branch_pen.setCosmetic(True)
        switch_pen = QPen(Qt.GlobalColor.gray, 0)
        switch_pen.setCosmetic(True)
        switch_pen.setStyle(Qt.PenStyle.DashLine)
        transformer_pen = QPen(Qt.GlobalColor.cyan, 0)
        transformer_pen.setCosmetic(True)
        highlight_pen = QPen(Qt.GlobalColor.yellow, 0)
        highlight_pen.setCosmetic(True)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, lod > 0.05)

        for idx in visible_indices:
            seg = self._segments[idx]
            etype = self._edge_types[idx]
            if idx == self._highlight_index:
                painter.setPen(highlight_pen)
            elif etype == "transformer":
                painter.setPen(transformer_pen)
            elif etype == "switch":
                painter.setPen(switch_pen)
            else:
                painter.setPen(branch_pen)
            painter.drawLine(seg.x1, seg.y1, seg.x2, seg.y2)

            if draw_transformers and etype == "transformer":
                mx, my = (seg.x1 + seg.x2) / 2, (seg.y1 + seg.y2) / 2
                r = max(3.0, 6.0 / lod)
                painter.setPen(transformer_pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(mx - r * 0.4, my), r * 0.5, r * 0.5)
                painter.drawEllipse(QPointF(mx + r * 0.4, my), r * 0.5, r * 0.5)

    def set_highlight(self, index: int | None) -> None:
        self._highlight_index = index
        self.update()

    def hit_test(self, scene_x: float, scene_y: float, threshold: float = 8.0) -> int | None:
        """Return edge index nearest to scene point, or None."""
        cx0 = int((scene_x - threshold) // self._grid.cell_size)
        cy0 = int((scene_y - threshold) // self._grid.cell_size)
        cx1 = int((scene_x + threshold) // self._grid.cell_size)
        cy1 = int((scene_y + threshold) // self._grid.cell_size)
        best_idx: int | None = None
        best_dist = threshold * threshold
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                for idx in self._grid._cells.get((cx, cy), []):
                    dist = self._grid.point_segment_distance(scene_x, scene_y, self._segments[idx])
                    if dist < best_dist:
                        best_dist = dist
                        best_idx = idx
        return best_idx


class BusItem(QGraphicsItem):
    """
    Bus node with PSS/E IDE-based symbology:
      IDE=3  Slack/Swing  — red square
      IDE=2  Generator/PV — magenta circle
      IDE=1  Load/PQ      — blue dot
    """

    _SIZE = {1: 3.0, 2: 3.0, 3: 4.0}
    _DEFAULT_SIZE = 3.0

    def __init__(self, bus: BusRecord, x: float, y: float) -> None:
        super().__init__()
        self.bus = bus
        self.setPos(x, y)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        self.setAcceptHoverEvents(True)
        self.setCacheMode(QGraphicsItem.CacheMode.DeviceCoordinateCache)
        self.setZValue(1)
        self._highlighted = False

    def _base_size(self) -> float:
        return self._SIZE.get(self.bus.ide, self._DEFAULT_SIZE)

    def boundingRect(self) -> QRectF:
        s = self._base_size() + 2
        return QRectF(-s, -s, 2 * s, 2 * s)

    def _colors(self) -> tuple[QColor, QPen]:
        if self._highlighted or self.isSelected():
            fill = QColor("#ffd700")
        elif self.bus.ide == 3:
            fill = QColor("#e53935")
        elif self.bus.ide == 2:
            fill = QColor("#e040fb")
        elif self.bus.ide == 1:
            fill = QColor("#42a5f5")
        else:
            fill = QColor("#9e9e9e")
        pen = QPen(Qt.PenStyle.NoPen)
        return fill, pen

    def set_highlighted(self, on: bool) -> None:
        self._highlighted = on
        self.update()

    def paint(self, painter: QPainter, option, widget=None) -> None:
        lod = option.levelOfDetailFromTransform(painter.worldTransform())
        fill, _ = self._colors()
        
        if lod < 0.5:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(fill))
            painter.drawEllipse(QRectF(-1, -1, 2, 2))
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        size = self._base_size()
        is_active = self._highlighted or self.isSelected()
        painter.setBrush(QBrush(fill))

        if self.bus.ide == 3:
            # Slack (IDE=3): Thick Red Rectangle (Busbar).
            painter.setPen(QPen(QColor("#ffd700") if is_active else fill.darker(120), 1.5))
            painter.drawRect(QRectF(-size, -size, 2 * size, 2 * size))
        elif self.bus.ide == 2:
            # Generator (IDE=2): Magenta Circle with small 'G'
            painter.setPen(QPen(QColor("#ffd700") if is_active else fill.darker(120), 1.5))
            painter.drawEllipse(QRectF(-size, -size, 2 * size, 2 * size))
            painter.setPen(QPen(Qt.GlobalColor.black if is_active else Qt.GlobalColor.white))
            font = painter.font()
            font.setPixelSize(int(size * 1.5))
            painter.setFont(font)
            painter.drawText(QRectF(-size, -size, 2 * size, 2 * size), Qt.AlignmentFlag.AlignCenter, "G")
        else:
            # Load (IDE=1): Solid Blue Circle.
            painter.setPen(QPen(QColor("#ffd700"), 1.5) if is_active else Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(-size, -size, 2 * size, 2 * size))

    def hoverEnterEvent(self, event) -> None:
        self.set_highlighted(True)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        if not self.isSelected():
            self.set_highlighted(False)
        super().hoverLeaveEvent(event)


class GraphView(QGraphicsView):
    """Pan/zoom topology view with hardware-friendly update modes."""

    bus_hovered = Signal(object)
    bus_selected = Signal(object)
    edge_hovered = Signal(object)
    edge_selected = Signal(object)
    selection_cleared = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setViewport(QOpenGLWidget())
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setCacheMode(QGraphicsView.CacheMode.CacheBackground)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)
        self.setOptimizationFlags(
            QGraphicsView.OptimizationFlag.DontAdjustForAntialiasing
            | QGraphicsView.OptimizationFlag.DontSavePainterState
        )
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setBackgroundBrush(QBrush(Qt.GlobalColor.black))

        self._edge_layer: QGraphicsPathItem | None = None
        self._bus_items: dict[int, BusItem] = {}
        self._edges: list[EdgeRecord] = []
        self._panning = False
        self._last_pan_pos = QPointF()
        self._highlighted_edge_idx: int | None = None

        self.setStyleSheet("border: none; background-color: #0d1117;")

    def load_topology(
        self,
        graph: GridGraph,
        layout: LayoutResult,
    ) -> None:
        self._scene.clear()
        self._bus_items.clear()

        self._edges = list(graph.edges)
        
        path = QPainterPath()
        for edge in self._edges:
            if edge.source in layout.positions and edge.target in layout.positions:
                x1, y1 = layout.positions[edge.source]
                x2, y2 = layout.positions[edge.target]
                path.moveTo(x1, y1)
                path.lineTo(x2, y2)
        
        self._edge_layer = QGraphicsPathItem(path)
        pen = QPen(QColor(0, 255, 255, 80), 0)
        pen.setCosmetic(True)
        self._edge_layer.setPen(pen)
        self._edge_layer.setZValue(-1)
        self._scene.addItem(self._edge_layer)

        for bus_id, bus in graph.buses.items():
            if bus_id not in layout.positions:
                continue
            x, y = layout.positions[bus_id]
            item = BusItem(bus, x, y)
            item.setZValue(1)
            self._bus_items[bus_id] = item
            self._scene.addItem(item)

        self.fit_to_view()

    def fit_to_view(self) -> None:
        rect = self._scene.itemsBoundingRect()
        if rect.isNull():
            return
        margin = max(rect.width(), rect.height()) * 0.05
        rect.adjust(-margin, -margin, margin, margin)
        self.resetTransform()
        self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, event: QWheelEvent) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.MiddleButton or (
            event.button() == Qt.MouseButton.LeftButton
            and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self._panning = True
            self._last_pan_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            scene_pos = self.mapToScene(event.position().toPoint())
            bus = self._hit_bus(scene_pos.x(), scene_pos.y())
            if bus:
                self._select_bus(bus)
                event.accept()
                return
            edge_idx = self._hit_edge(scene_pos.x(), scene_pos.y())
            if edge_idx is not None:
                self._select_edge(edge_idx)
                event.accept()
                return
            self._clear_selection()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._panning:
            delta = event.position() - self._last_pan_pos
            self._last_pan_pos = event.position()
            self.horizontalScrollBar().setValue(
                int(self.horizontalScrollBar().value() - delta.x())
            )
            self.verticalScrollBar().setValue(
                int(self.verticalScrollBar().value() - delta.y())
            )
            event.accept()
            return

        scene_pos = self.mapToScene(event.position().toPoint())
        bus = self._hit_bus(scene_pos.x(), scene_pos.y())
        if bus:
            self.bus_hovered.emit(bus.bus)
            return
        edge_idx = self._hit_edge(scene_pos.x(), scene_pos.y())
        if edge_idx is not None:
            self.edge_hovered.emit(self._edges[edge_idx])
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._panning:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _hit_bus(self, x: float, y: float) -> BusItem | None:
        items = self._scene.items(QPointF(x, y), Qt.ItemSelectionMode.IntersectsItemShape)
        for item in items:
            if isinstance(item, BusItem):
                return item
        return None

    def _hit_edge(self, x: float, y: float) -> int | None:
        return None

    def _select_bus(self, item: BusItem) -> None:
        self._clear_selection(emit=False)
        item.setSelected(True)
        item.set_highlighted(True)
        self.bus_selected.emit(item.bus)

    def _select_edge(self, idx: int) -> None:
        self._clear_selection(emit=False)
        self._highlighted_edge_idx = idx
        self.edge_selected.emit(self._edges[idx])

    def _clear_selection(self, emit: bool = True) -> None:
        for item in self._bus_items.values():
            item.setSelected(False)
            item.set_highlighted(False)
        self._highlighted_edge_idx = None
        if emit:
            self.selection_cleared.emit()
