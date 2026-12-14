"""High-performance graph layout via python-igraph (C-backed)."""

from __future__ import annotations

import random
from dataclasses import dataclass

import igraph as ig

from grid_viz.engine.graph import GridGraph


@dataclass
class LayoutResult:
    positions: dict[int, tuple[float, float]]
    width: float
    height: float


def compute_layout(
    graph: GridGraph,
    *,
    algorithm: str = "lgl",
    n_iterations: int = 50,
    seed: int = 42,
) -> LayoutResult:
    """
    Compute 2-D node positions for the graph.

    Uses igraph's Large Graph Layout (``lgl``) or Kamada-Kawai (``kk``)
    layout — both are C-backed and handle 15k+ nodes in seconds.

    Parameters
    ----------
    graph:
        Filtered main-island graph.
    algorithm:
        ``lgl`` (Large Graph Layout) or ``kk`` (Kamada-Kawai).
    n_iterations:
        Iteration count for force-directed layouts.
    seed:
        Random seed for reproducibility.
    """
    bus_ids = sorted(graph.buses.keys())
    if not bus_ids:
        return LayoutResult(positions={}, width=0.0, height=0.0)

    id_to_index = {bid: idx for idx, bid in enumerate(bus_ids)}
    edges = [
        (id_to_index[e.source], id_to_index[e.target])
        for e in graph.edges
        if e.source in id_to_index and e.target in id_to_index
    ]

    g = ig.Graph(n=len(bus_ids), edges=edges, directed=False)

    if algorithm == "kk":
        layout_coords = g.layout_kamada_kawai()
    else:
        random.seed(seed)
        layout_coords = g.layout_lgl()

    positions: dict[int, tuple[float, float]] = {}
    xs: list[float] = []
    ys: list[float] = []

    if layout_coords:
        raw_xs = [c[0] for c in layout_coords]
        raw_ys = [c[1] for c in layout_coords]
        min_x, max_x = min(raw_xs), max(raw_xs)
        min_y, max_y = min(raw_ys), max(raw_ys)
        range_x = max(max_x - min_x, 1e-6)
        range_y = max(max_y - min_y, 1e-6)

        for idx, bid in enumerate(bus_ids):
            # Scale output coordinates so they span a bounding box of -10000 to +10000
            x = ((layout_coords[idx][0] - min_x) / range_x) * 20000.0 - 10000.0
            y = ((layout_coords[idx][1] - min_y) / range_y) * 20000.0 - 10000.0
            positions[bid] = (x, y)
            xs.append(x)
            ys.append(y)

    width = max(xs) - min(xs) if xs else 1.0
    height = max(ys) - min(ys) if ys else 1.0
    return LayoutResult(positions=positions, width=max(width, 1.0), height=max(height, 1.0))
