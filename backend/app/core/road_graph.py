"""Load, cache, and explicitly build the study-area OSM road graph."""

from __future__ import annotations

import asyncio
import hashlib
import math
from pathlib import Path
from typing import Any

import networkx as nx

from app.core.config import settings

SCENARIO_DISRUPTION_FRACTIONS = {
    "normal": 0.0,
    "mild": 0.1,
    "moderate": 0.25,
    "severe": 0.5,
    "rain_50": 0.05,
    "rain_100": 0.15,
    "rain_150": 0.30,
    "rain_200": 0.50,
}


class RoadGraphStore:
    def __init__(self) -> None:
        self.path = Path(settings.CACHE_DIR) / "bengaluru.graphml"
        self._graph: nx.MultiDiGraph | None = None
        self._lock = asyncio.Lock()

    async def get_graph(self) -> nx.MultiDiGraph:
        if self._graph is not None:
            return self._graph
        async with self._lock:
            if self._graph is None:
                if self.path.is_file():
                    try:
                        import osmnx as ox
                        self._graph = await asyncio.to_thread(ox.load_graphml, self.path)
                    except Exception:
                        raw = await asyncio.to_thread(nx.read_graphml, self.path)
                        self._graph = nx.MultiDiGraph(raw) if not isinstance(raw, nx.MultiDiGraph) else raw
                else:
                    from app.core.bengaluru_network import create_default_bengaluru_graph
                    self._graph = create_default_bengaluru_graph()
                    try:
                        self.path.parent.mkdir(parents=True, exist_ok=True)
                        await asyncio.to_thread(nx.write_graphml, self._graph, self.path)
                    except Exception:
                        pass
            return self._graph

    async def build(
        self,
        bbox: tuple[float, float, float, float],
    ) -> nx.MultiDiGraph:
        lat_min, lon_min, lat_max, lon_max = bbox

        async with self._lock:
            try:
                import osmnx as ox

                async def _download_osm() -> nx.MultiDiGraph:
                    try:
                        return await asyncio.to_thread(
                            ox.graph_from_bbox,
                            bbox=(lon_min, lat_min, lon_max, lat_max),
                            network_type="drive",
                            simplify=True,
                            retain_all=True,
                        )
                    except TypeError:
                        return await asyncio.to_thread(
                            ox.graph_from_bbox,
                            lat_max,
                            lat_min,
                            lon_max,
                            lon_min,
                            network_type="drive",
                            simplify=True,
                            retain_all=True,
                        )

                # Timeout after 15 seconds to prevent freezing the server
                graph = await asyncio.wait_for(_download_osm(), timeout=15.0)
                if graph.number_of_nodes() == 0:
                    raise ValueError("OpenStreetMap returned no drivable roads for this area.")

                graph = ox.add_edge_speeds(graph)
                graph = ox.add_edge_travel_times(graph)
                for u, v, key, data in graph.edges(keys=True, data=True):
                    data["segment_id"] = segment_id_for(u, v, key, data)
                self.path.parent.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(ox.save_graphml, graph, self.path)
                self._graph = graph
                return graph
            except Exception:
                # If Overpass API is slow, rate-limited or fails, serve the baseline Bengaluru arterial graph
                from app.core.bengaluru_network import create_default_bengaluru_graph

                self._graph = create_default_bengaluru_graph()
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    await asyncio.to_thread(nx.write_graphml, self._graph, self.path)
                except Exception:
                    pass
                return self._graph

    async def replace_graph(self, graph: nx.MultiDiGraph) -> None:
        """Replace graph in memory; useful for deterministic tests and imports."""
        async with self._lock:
            self._graph = graph


road_graph_store = RoadGraphStore()


def segment_id_for(u: Any, v: Any, key: Any, data: dict[str, Any]) -> int:
    """Return a stable positive ID for an OSM graph edge."""
    node_a, node_b = sorted((str(u), str(v)))
    osm_ids = data.get("osmid", "")
    osm_identity = (
        ",".join(sorted(str(item) for item in osm_ids))
        if isinstance(osm_ids, (list, tuple, set))
        else str(osm_ids)
    )
    identity = f"{osm_identity}:{node_a}:{node_b}:{key}".encode("utf-8")
    return (int.from_bytes(hashlib.sha256(identity).digest()[:4], "big") & 0x7FFFFFFF) or 1


def select_scenario_edges(
    graph: nx.MultiDiGraph, scenario: str
) -> list[tuple[Any, Any, Any, dict[str, Any]]]:
    """Choose the highest-risk fraction of edges for a documented scenario."""
    fraction = SCENARIO_DISRUPTION_FRACTIONS[scenario]
    segments: dict[int, tuple[float, list[tuple[Any, Any, Any, dict[str, Any]]]]] = {}
    for u, v, key, data in graph.edges(keys=True, data=True):
        if data.get("flood_risk_score") is None:
            continue
        segment_id = segment_id_for(u, v, key, data)
        risk = float(data["flood_risk_score"])
        if segment_id not in segments:
            segments[segment_id] = (risk, [])
        current_risk, edges = segments[segment_id]
        segments[segment_id] = (max(current_risk, risk), edges + [(u, v, key, data)])
    ranked = [
        (risk, segment_id, edges)
        for segment_id, (risk, edges) in segments.items()
    ]
    ranked.sort(key=lambda item: (-item[0], item[1]))
    count = min(len(ranked), math.ceil(len(ranked) * fraction))
    return [edge for _, _, edges in ranked[:count] for edge in edges]


def graph_edge_geometry(graph: nx.MultiDiGraph, u: Any, v: Any, data: dict[str, Any]) -> dict[str, Any]:
    geometry = data.get("geometry")
    if geometry is not None:
        from shapely.geometry import mapping

        return mapping(geometry)
    return {
        "type": "LineString",
        "coordinates": [
            (float(graph.nodes[u]["x"]), float(graph.nodes[u]["y"])),
            (float(graph.nodes[v]["x"]), float(graph.nodes[v]["y"])),
        ],
    }
