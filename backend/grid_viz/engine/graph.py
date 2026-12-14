"""Graph engine: adjacency construction, DSU island detection, main-grid filtering."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from grid_viz.parser.psse_parser import BusRecord, EdgeRecord, ParseResult


@dataclass
class GridGraph:
    """Undirected graph of the power network."""

    buses: dict[int, BusRecord]
    edges: list[EdgeRecord]
    adjacency: dict[int, set[int]] = field(default_factory=dict)
    component_id: dict[int, int] = field(default_factory=dict)
    component_sizes: dict[int, int] = field(default_factory=dict)
    main_component_id: int = 0

    @property
    def bus_count(self) -> int:
        return len(self.buses)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    def neighbors(self, bus_id: int) -> set[int]:
        return self.adjacency.get(bus_id, set())

    def build_adjacency(self) -> None:
        adj: dict[int, set[int]] = defaultdict(set)
        for bus_id in self.buses:
            adj[bus_id]  # ensure isolated buses appear
        for edge in self.edges:
            adj[edge.source].add(edge.target)
            adj[edge.target].add(edge.source)
        self.adjacency = dict(adj)

    def compute_components(self) -> None:
        """Assign connected components via iterative DFS."""
        visited: set[int] = set()
        component_id: dict[int, int] = {}
        component_sizes: dict[int, int] = {}
        next_id = 0

        for start in self.adjacency:
            if start in visited:
                continue
            stack = [start]
            visited.add(start)
            size = 0
            while stack:
                node = stack.pop()
                size += 1
                component_id[node] = next_id
                for neighbor in self.adjacency[node]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        stack.append(neighbor)
            component_sizes[next_id] = size
            next_id += 1

        self.component_id = component_id
        self.component_sizes = component_sizes
        if component_sizes:
            self.main_component_id = max(component_sizes, key=component_sizes.get)

    def filter_to_component(self, component_id: int) -> None:
        """Keep only buses and edges belonging to the given component."""
        keep_buses = {
            bid for bid, cid in self.component_id.items() if cid == component_id
        }
        self.buses = {bid: bus for bid, bus in self.buses.items() if bid in keep_buses}
        self.edges = [
            edge
            for edge in self.edges
            if edge.source in keep_buses and edge.target in keep_buses
        ]
        self.build_adjacency()
        self.compute_components()


class _UnionFind:
    """Disjoint Set Union for component size ranking."""

    def __init__(self) -> None:
        self.parent: dict[int, int] = {}
        self.rank: dict[int, int] = {}

    def add(self, x: int) -> None:
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def from_parse_result(result: ParseResult) -> GridGraph:
    """Build a GridGraph from parser output, keeping only valid buses."""
    buses = {bid: result.buses[bid] for bid in result.valid_bus_ids if bid in result.buses}
    edges = [
        edge
        for edge in result.edges
        if edge.source in buses and edge.target in buses
    ]
    graph = GridGraph(buses=buses, edges=edges)
    graph.build_adjacency()
    graph.compute_components()
    return graph


def filter_main_island(graph: GridGraph) -> tuple[GridGraph, int, int]:
    """
    Discard all islands except the largest connected component.

    Returns (filtered_graph, islands_before, islands_after).
    """
    islands_before = len(graph.component_sizes)
    main_id = graph.main_component_id
    graph.filter_to_component(main_id)
    return graph, islands_before, 1
