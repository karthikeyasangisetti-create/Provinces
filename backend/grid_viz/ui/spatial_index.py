"""Spatial hash grid for fast viewport culling and hit testing."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Segment:
    x1: float
    y1: float
    x2: float
    y2: float
    index: int


class SpatialGrid:
    """Uniform grid indexing line segments by bounding box."""

    def __init__(self, cell_size: float = 50.0) -> None:
        self.cell_size = max(cell_size, 1.0)
        self._cells: dict[tuple[int, int], list[int]] = {}
        self.segments: list[Segment] = []

    def clear(self) -> None:
        self._cells.clear()
        self.segments.clear()

    def _cell_key(self, x: float, y: float) -> tuple[int, int]:
        return (int(x // self.cell_size), int(y // self.cell_size))

    def _insert_segment(self, seg: Segment) -> None:
        min_x = min(seg.x1, seg.x2)
        max_x = max(seg.x1, seg.x2)
        min_y = min(seg.y1, seg.y2)
        max_y = max(seg.y1, seg.y2)
        cx0, cy0 = self._cell_key(min_x, min_y)
        cx1, cy1 = self._cell_key(max_x, max_y)
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                self._cells.setdefault((cx, cy), []).append(seg.index)

    def build(self, segments: list[Segment]) -> None:
        self.clear()
        self.segments = segments
        for seg in segments:
            self._insert_segment(seg)

    def query_rect(self, min_x: float, min_y: float, max_x: float, max_y: float) -> list[int]:
        cx0, cy0 = self._cell_key(min_x, min_y)
        cx1, cy1 = self._cell_key(max_x, max_y)
        seen: set[int] = set()
        result: list[int] = []
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                for idx in self._cells.get((cx, cy), []):
                    if idx not in seen:
                        seen.add(idx)
                        result.append(idx)
        return result

    @staticmethod
    def point_segment_distance(px: float, py: float, seg: Segment) -> float:
        """Squared distance from point to segment."""
        dx = seg.x2 - seg.x1
        dy = seg.y2 - seg.y1
        if dx == 0 and dy == 0:
            ddx = px - seg.x1
            ddy = py - seg.y1
            return ddx * ddx + ddy * ddy
        t = max(0.0, min(1.0, ((px - seg.x1) * dx + (py - seg.y1) * dy) / (dx * dx + dy * dy)))
        proj_x = seg.x1 + t * dx
        proj_y = seg.y1 + t * dy
        ddx = px - proj_x
        ddy = py - proj_y
        return ddx * ddx + ddy * ddy
