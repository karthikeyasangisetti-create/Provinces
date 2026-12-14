"""Property sidebar for selected buses and edges."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from grid_viz.parser.psse_parser import BusRecord, EdgeRecord

IDE_LABELS = {
    1: "Load / PQ (IDE=1)",
    2: "Generator / PV (IDE=2)",
    3: "Slack / Swing (IDE=3)",
    4: "Out of Service (IDE=4)",
}


class PropertyPanel(QWidget):
    """Right-hand panel showing raw PSS/E properties for the selection."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(260)
        self.setMaximumWidth(360)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        title = QLabel("Properties")
        title.setStyleSheet("font-size: 14px; font-weight: 600; color: #e0e6f0;")
        outer.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll, stretch=1)

        self._content = QWidget()
        self._form = QFormLayout(self._content)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setSpacing(6)
        scroll.setWidget(self._content)

        self._placeholder = QLabel("Hover or click a bus or branch.")
        self._placeholder.setWordWrap(True)
        self._placeholder.setStyleSheet("color: #8a95a8;")
        self._form.addRow(self._placeholder)

        self.setStyleSheet(
            """
            PropertyPanel, QScrollArea, QWidget {
                background-color: #1a1f2b;
                color: #c8d0dc;
            }
            QLabel { color: #c8d0dc; }
            """
        )

    def clear(self) -> None:
        self._clear_form()
        self._placeholder = QLabel("Hover or click a bus or branch.")
        self._placeholder.setWordWrap(True)
        self._placeholder.setStyleSheet("color: #8a95a8;")
        self._form.addRow(self._placeholder)

    def _clear_form(self) -> None:
        while self._form.count():
            item = self._form.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _add_field(self, label: str, value: str) -> None:
        name = QLabel(label)
        name.setStyleSheet("color: #8a95a8; font-size: 11px;")
        val = QLabel(value)
        val.setWordWrap(True)
        val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._form.addRow(name, val)

    def show_bus(self, bus: BusRecord, connections: list[int]) -> None:
        self._clear_form()
        self._add_field("Bus ID", str(bus.bus_id))
        self._add_field("Name", bus.name or "—")
        self._add_field("Base kV", f"{bus.base_kv:.2f}")
        self._add_field("Type (IDE)", IDE_LABELS.get(bus.ide, f"Unknown (IDE={bus.ide})"))
        self._add_field("Area", str(bus.area))
        self._add_field("Zone", str(bus.zone))
        self._add_field("VM (pu)", f"{bus.vm:.4f}")
        self._add_field("VA (deg)", f"{bus.va:.2f}")
        conn_str = ", ".join(str(c) for c in sorted(connections)[:20])
        if len(connections) > 20:
            conn_str += f" … (+{len(connections) - 20} more)"
        self._add_field("Connections", conn_str or "—")

    def show_edge(self, edge: EdgeRecord) -> None:
        self._clear_form()
        self._add_field("From Bus", str(edge.source))
        self._add_field("To Bus", str(edge.target))
        self._add_field("Type", edge.edge_type.upper())
        self._add_field("Status", str(edge.status))
        if edge.raw_fields:
            preview = ", ".join(edge.raw_fields[:8])
            if len(edge.raw_fields) > 8:
                preview += ", …"
            self._add_field("Raw Fields", preview)

    def show_stats(self, buses: int, edges: int, islands_removed: int) -> None:
        self._clear_form()
        self._add_field("Buses (main grid)", str(buses))
        self._add_field("Edges (main grid)", str(edges))
        self._add_field("Islands removed", str(islands_removed))
