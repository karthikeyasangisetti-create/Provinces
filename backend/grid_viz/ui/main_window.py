"""Main application window with progress reporting."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from grid_viz.engine.graph import filter_main_island, from_parse_result
from grid_viz.layout.layout_engine import LayoutResult, compute_layout
from grid_viz.parser.psse_parser import parse_raw_file
from grid_viz.ui.graph_view import GraphView
from grid_viz.ui.sidebar import PropertyPanel

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _LoadWorker(QThread):
    """Background worker for parse → island filter → layout pipeline."""

    progress = Signal(str, int)
    finished_ok = Signal(object, object, int)
    failed = Signal(str)

    def __init__(self, raw_path: str) -> None:
        super().__init__()
        self.raw_path = raw_path

    def run(self) -> None:
        try:
            self.progress.emit("Parsing PSS/E .raw file…", 10)
            result = parse_raw_file(self.raw_path)

            self.progress.emit("Building graph & detecting islands…", 35)
            graph = from_parse_result(result)
            islands_before = len(graph.component_sizes)

            self.progress.emit("Filtering to main grid island…", 55)
            graph, _, _ = filter_main_island(graph)
            islands_removed = max(0, islands_before - 1)

            self.progress.emit("Computing layout (igraph)…", 75)
            layout = compute_layout(graph)

            self.progress.emit("Done", 100)
            self.finished_ok.emit(graph, layout, islands_removed)
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Grid Topology Visualizer")
        self.resize(1400, 900)
        self._graph = None
        self._worker: _LoadWorker | None = None
        self._progress: QProgressDialog | None = None

        self._apply_dark_theme()
        self._build_toolbar()
        self._build_central()
        self._build_statusbar()

    def _apply_dark_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #0d1117;
                color: #e0e6f0;
            }
            QToolBar {
                background-color: #161b22;
                border-bottom: 1px solid #30363d;
                spacing: 6px;
                padding: 4px;
            }
            QPushButton {
                background-color: #21262d;
                color: #e0e6f0;
                border: 1px solid #30363d;
                border-radius: 4px;
                padding: 6px 14px;
            }
            QPushButton:hover { background-color: #30363d; }
            QStatusBar {
                background-color: #161b22;
                color: #8a95a8;
                border-top: 1px solid #30363d;
            }
            """
        )

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        open_btn = QPushButton("Open .raw")
        open_btn.clicked.connect(self._open_file)
        toolbar.addWidget(open_btn)

        fit_btn = QPushButton("Fit to Screen")
        fit_btn.clicked.connect(self._fit_view)
        toolbar.addWidget(fit_btn)

        hint = QLabel("  Pan: Shift+Drag / Middle-click  |  Zoom: Mouse wheel")
        hint.setStyleSheet("color: #8a95a8; padding-left: 12px;")
        toolbar.addWidget(hint)

        legend = QLabel("  ■ Slack  ● PV  ● PQ")
        legend.setStyleSheet(
            "color: #8a95a8; padding-left: 16px; "
            "font-size: 11px;"
        )
        toolbar.addWidget(legend)

    def load_file(self, path: str) -> None:
        """Load a PSS/E .raw file (public API for run.py and tests)."""
        self._load_file(path)

    def _build_central(self) -> None:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._view = GraphView()
        self._panel = PropertyPanel()

        layout.addWidget(self._view, stretch=1)
        layout.addWidget(self._panel)

        self.setCentralWidget(container)

        self._view.bus_hovered.connect(self._on_bus_hover)
        self._view.bus_selected.connect(self._on_bus_select)
        self._view.edge_hovered.connect(self._on_edge_hover)
        self._view.edge_selected.connect(self._on_edge_select)
        self._view.selection_cleared.connect(self._panel.clear)

    def _build_statusbar(self) -> None:
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Ready — open a PSS/E .raw file to begin.")

    def _open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open PSS/E Raw File",
            str(PROJECT_ROOT),
            "PSS/E Raw Files (*.raw);;All Files (*)",
        )
        if path:
            self._load_file(path)

    def _load_file(self, path: str) -> None:
        if self._worker and self._worker.isRunning():
            return

        self._progress = QProgressDialog("Loading…", None, 0, 100, self)
        self._progress.setWindowTitle("Loading Grid")
        self._progress.setWindowModality(Qt.WindowModality.WindowModal)
        self._progress.setMinimumDuration(0)
        self._progress.setValue(0)
        self._progress.show()

        self._worker = _LoadWorker(path)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_loaded)
        self._worker.failed.connect(self._on_load_failed)
        self._worker.start()

        self._status.showMessage(f"Loading {Path(path).name}…")

    def _on_progress(self, message: str, value: int) -> None:
        if self._progress:
            self._progress.setLabelText(message)
            self._progress.setValue(value)

    def _on_loaded(self, graph, layout: LayoutResult, islands_removed: int) -> None:
        if self._progress:
            self._progress.close()
            self._progress = None

        self._graph = graph
        self._view.load_topology(graph, layout)
        self._panel.show_stats(graph.bus_count, graph.edge_count, islands_removed)
        self._status.showMessage(
            f"Loaded main grid: {graph.bus_count:,} buses, "
            f"{graph.edge_count:,} edges ({islands_removed} smaller islands removed)"
        )

    def _on_load_failed(self, message: str) -> None:
        if self._progress:
            self._progress.close()
            self._progress = None
        QMessageBox.critical(self, "Load Failed", message)
        self._status.showMessage("Load failed.")

    def _fit_view(self) -> None:
        self._view.fit_to_view()

    def _on_bus_hover(self, bus) -> None:
        if self._graph:
            self._panel.show_bus(bus, sorted(self._graph.neighbors(bus.bus_id)))

    def _on_bus_select(self, bus) -> None:
        if self._graph:
            self._panel.show_bus(bus, sorted(self._graph.neighbors(bus.bus_id)))

    def _on_edge_hover(self, edge) -> None:
        self._panel.show_edge(edge)

    def _on_edge_select(self, edge) -> None:
        self._panel.show_edge(edge)
