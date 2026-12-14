"""PSS/E .raw file parser — core extraction logic preserved from extract_edges.py."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator


@dataclass(frozen=True)
class BusRecord:
    bus_id: int
    name: str
    base_kv: float
    ide: int
    area: int
    zone: int
    vm: float
    va: float
    raw_fields: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class EdgeRecord:
    source: int
    target: int
    edge_type: str  # branch | switch | transformer
    status: int
    raw_fields: tuple[str, ...] = field(default_factory=tuple)


@dataclass
class ParseResult:
    buses: dict[int, BusRecord]
    edges: list[EdgeRecord]
    valid_bus_ids: set[int]


def _strip_quotes(value: str) -> str:
    return value.strip().strip("'")


def parse_raw_file(file_iterator: Iterator[str]) -> ParseResult:
    """
    Parse a PSS/E v35+ .raw file into bus and edge records.

    TRANSFORMER look-ahead iterator and BRANCH index-23 status check are
    preserved exactly from the original extract_edges.py implementation.
    """
    edges: set[tuple[int, int, str, int, tuple[str, ...]]] = set()
    buses: dict[int, BusRecord] = {}
    valid_buses: set[int] = set()
    current_section: str | None = None

    for line in file_iterator:
        line = line.strip()

        if not line or line.startswith("@!"):
            continue

        if line.startswith("0 /") or line.startswith("0,"):
            line = line.upper()
            if "BEGIN BUS DATA" in line:
                current_section = "BUS"
            elif "BEGIN BRANCH DATA" in line:
                current_section = "BRANCH"
            elif "BEGIN TRANSFORMER DATA" in line:
                current_section = "TRANSFORMER"
            elif "BEGIN SYSTEM SWITCHING DEVICE DATA" in line:
                current_section = "SWITCH"
            else:
                current_section = "OTHER"
            continue

        parts = line.split(",")
        if current_section == "BUS":
            if len(parts) >= 4:
                try:
                    bus_id = int(parts[0].strip())
                    ide = int(parts[3].strip())
                    if ide != 4:
                        valid_buses.add(bus_id)
                        name = _strip_quotes(parts[1]) if len(parts) > 1 else ""
                        base_kv = float(parts[2].strip()) if len(parts) > 2 else 0.0
                        area = int(parts[4].strip()) if len(parts) > 4 else 0
                        zone = int(parts[5].strip()) if len(parts) > 5 else 0
                        vm = float(parts[6].strip()) if len(parts) > 6 else 1.0
                        va = float(parts[7].strip()) if len(parts) > 7 else 0.0
                        buses[bus_id] = BusRecord(
                            bus_id=bus_id,
                            name=name,
                            base_kv=base_kv,
                            ide=ide,
                            area=area,
                            zone=zone,
                            vm=vm,
                            va=va,
                            raw_fields=tuple(p.strip() for p in parts),
                        )
                except ValueError:
                    continue

        elif current_section in ["BRANCH", "SWITCH"]:
            if len(parts) >= 24:
                try:
                    u = int(parts[0].strip())
                    v = int(parts[1].strip())

                    status = 1
                    try:
                        if current_section == "BRANCH":
                            status = int(float(parts[23].strip()))
                    except Exception:
                        pass
                    if status != 0:
                        edge_type = "branch" if current_section == "BRANCH" else "switch"
                        edges.add((u, v, edge_type, status, tuple(p.strip() for p in parts)))
                except ValueError:
                    continue

        elif current_section == "TRANSFORMER":
            if len(parts) >= 3:
                try:
                    u = int(parts[0].strip())
                    v = int(parts[1].strip())
                    k_str = parts[2].strip()

                    is_3_winding = False
                    k = 0
                    if k_str.isdigit() and int(k_str) > 0:
                        is_3_winding = True
                        k = int(k_str)

                    raw_fields = tuple(p.strip() for p in parts)
                    pairs = [(u, v)]
                    if is_3_winding:
                        pairs.extend([(v, k), (u, k)])

                    for a, b in pairs:
                        if a in valid_buses and b in valid_buses:
                            edges.add((a, b, "transformer", 1, raw_fields))

                    lines_to_skip = 4 if is_3_winding else 3
                    for _ in range(lines_to_skip):
                        next(file_iterator, None)

                except ValueError:
                    continue

    edge_records = [
        EdgeRecord(source=u, target=v, edge_type=etype, status=status, raw_fields=fields)
        for u, v, etype, status, fields in edges
    ]

    return ParseResult(buses=buses, edges=edge_records, valid_bus_ids=valid_buses)
