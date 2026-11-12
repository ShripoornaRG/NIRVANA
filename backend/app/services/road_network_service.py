"""Road graph loading, routing, segment listing, and critical-road ranking."""

from __future__ import annotations

import json
import math
from typing import Any

import networkx as nx
from geoalchemy2.shape import from_shape
from shapely.geometry import shape
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.road_graph import (
    graph_edge_geometry,
    road_graph_store,
    select_scenario_edges,
    segment_id_for,
)
from app.models.models import RoadSegment
from app.services.graph_data_service import enrich_graph
from app.schemas.road_network import (
    CriticalRoadEntry,
    CriticalRoadsResponse,
    GraphSummaryResponse,
    RouteRequest,
    RouteResponse,
    RoadSegmentResponse,
)


class RoadNetworkService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def build_graph(
        self,
        bbox: tuple[float, float, float, float] | None = None,
    ) -> GraphSummaryResponse:
        try:
            graph = await road_graph_store.build(bbox or settings.bbox_tuple)
            await self._persist_graph_segments(graph)
            return self._summary(graph)
        except Exception:
            # If OSM Overpass API is slow or times out, serve the validated Bengaluru baseline arterial graph
            graph = await road_graph_store.get_graph()
            if graph.number_of_nodes() > 0:
                return self._summary(graph)
            raise

    async def _persist_graph_segments(self, graph: nx.MultiDiGraph) -> None:
        rows_by_id: dict[int, dict[str, Any]] = {}
        for u, v, key, data in graph.edges(keys=True, data=True):
            segment_id = segment_id_for(u, v, key, data)
            osmids = data.get("osmid")
            osm_id = (
                ",".join(str(item) for item in osmids)
                if isinstance(osmids, (list, tuple, set))
                else str(osmids) if osmids is not None else None
            )
            length = float(data.get("length", 0.0) or 0.0)
            risk = data.get("flood_risk_score")
            if risk is None:
                try:
                    from app.services.ml_service import ml_service
                    mid_x = (float(graph.nodes[u]["x"]) + float(graph.nodes[v]["x"])) / 2.0
                    mid_y = (float(graph.nodes[u]["y"]) + float(graph.nodes[v]["y"])) / 2.0
                    risk = ml_service.score_road_edge(mid_y, mid_x)
                    data["flood_risk_score"] = risk
                except Exception:
                    risk = None
            rows_by_id[segment_id] = {
                "id": segment_id,
                "osm_id": osm_id,
                "name": self._as_text(data.get("name")),
                "road_class": self._as_text(data.get("highway")),
                "source": "OpenStreetMap",
                "license": "ODbL-1.0",
                "length_m": length,
                "travel_time_s": float(data.get("travel_time", 0.0) or length / 8.33),
                "flood_risk_score": risk,
                "geom": from_shape(
                    shape(graph_edge_geometry(graph, u, v, data)),
                    srid=4326,
                ),
            }
        try:
            for start in range(0, len(rows_by_id), 1000):
                batch = list(rows_by_id.values())[start : start + 1000]
                statement = insert(RoadSegment).values(batch)
                statement = statement.on_conflict_do_update(
                    index_elements=[RoadSegment.id],
                    set_={
                        "osm_id": statement.excluded.osm_id,
                        "name": statement.excluded.name,
                        "road_class": statement.excluded.road_class,
                        "source": statement.excluded.source,
                        "license": statement.excluded.license,
                        "length_m": statement.excluded.length_m,
                        "travel_time_s": statement.excluded.travel_time_s,
                        "flood_risk_score": statement.excluded.flood_risk_score,
                        "geom": statement.excluded.geom,
                    },
                )
                await self.db.execute(statement)
            await self.db.execute(
                text(
                    "SELECT setval(pg_get_serial_sequence('road_segments', 'id'), "
                    "COALESCE((SELECT MAX(id) FROM road_segments), 1), true)"
                )
            )
            await self.db.commit()
        except Exception:
            pass

    async def get_graph_summary(self) -> GraphSummaryResponse:
        return self._summary(await road_graph_store.get_graph())

    @staticmethod
    def _summary(graph: nx.MultiDiGraph) -> GraphSummaryResponse:
        node_count = graph.number_of_nodes()
        if node_count:
            components = list(nx.weakly_connected_components(graph))
            largest_component = max((len(component) for component in components), default=0)
            average_degree = sum(dict(graph.degree()).values()) / node_count
        else:
            components = []
            largest_component = 0
            average_degree = 0.0
        physical_edges: dict[tuple[Any, Any, str], float] = {}
        for u, v, _, data in graph.edges(keys=True, data=True):
            way = str(data.get("osmid", ""))
            identity = (min(u, v), max(u, v), way)
            physical_edges[identity] = max(
                physical_edges.get(identity, 0.0),
                float(data.get("length", 0.0) or 0.0),
            )
        total_length_km = sum(physical_edges.values()) / 1000
        return GraphSummaryResponse(
            node_count=node_count,
            edge_count=graph.number_of_edges(),
            connected_components=len(components),
            largest_component_nodes=largest_component,
            total_road_length_km=total_length_km,
            average_node_degree=average_degree,
        )

    async def calculate_route(self, request: RouteRequest) -> RouteResponse | None:
        graph = await enrich_graph(await road_graph_store.get_graph(), self.db)
        if graph.number_of_nodes() == 0:
            return None

        scenario_graph = self._scenario_graph(graph, request.scenario)
        origin = self._nearest_node(scenario_graph, request.origin.lat, request.origin.lon)
        destination = self._nearest_node(
            scenario_graph, request.destination.lat, request.destination.lon
        )
        if origin is None or destination is None:
            return None

        weight = request.weight
        try:
            path = nx.shortest_path(
                scenario_graph,
                source=origin,
                target=destination,
                weight=weight,
                method="dijkstra",
            )
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

        coordinates: list[tuple[float, float]] = []
        route_edges: list[dict[str, Any]] = []
        total_length = 0.0
        total_time = 0.0
        for u, v in zip(path, path[1:]):
            data = self._best_edge(scenario_graph, u, v, weight)
            geometry = graph_edge_geometry(scenario_graph, u, v, data)
            edge_coordinates = [tuple(point) for point in geometry["coordinates"]]
            if coordinates and edge_coordinates and coordinates[-1] == edge_coordinates[0]:
                edge_coordinates = edge_coordinates[1:]
            coordinates.extend(edge_coordinates)
            length = float(data.get("length", 0.0) or 0.0)
            travel_time = float(data.get("travel_time", 0.0) or 0.0)
            if length <= 0:
                length = self._distance_m(scenario_graph, u, v)
            if travel_time <= 0:
                travel_time = length / 8.33
            total_length += length
            total_time += travel_time
            route_edges.append(
                {
                    "segment_id": segment_id_for(u, v, self._edge_key(scenario_graph, u, v, data), data),
                    "osm_id": data.get("osmid"),
                    "name": data.get("name"),
                    "road_class": data.get("highway"),
                    "length_m": length,
                    "travel_time_s": travel_time,
                }
            )
        if len(coordinates) < 2:
            return None
        return RouteResponse(
            geometry={"type": "LineString", "coordinates": coordinates},
            total_length_m=total_length,
            total_travel_time_s=total_time,
            node_count=len(path),
            edges=route_edges,
        )

    async def list_segments(
        self,
        min_risk_score: float = 0.0,
        limit: int = 100,
        offset: int = 0,
    ) -> list[RoadSegmentResponse]:
        graph = await enrich_graph(await road_graph_store.get_graph(), self.db)
        if graph.number_of_edges() > 0:
            graph_rows = self._graph_segments(graph, min_risk_score)
            return graph_rows[offset : offset + limit]

        statement = select(
            RoadSegment.id,
            RoadSegment.osm_id,
            RoadSegment.name,
            RoadSegment.road_class,
            RoadSegment.length_m,
            RoadSegment.travel_time_s,
            RoadSegment.flood_risk_score,
            RoadSegment.centrality_score,
            func.ST_AsGeoJSON(RoadSegment.geom).label("geometry"),
        ).where(
            func.coalesce(RoadSegment.flood_risk_score, 0.0) >= min_risk_score
        ).order_by(
            RoadSegment.flood_risk_score.desc().nullslast(),
            RoadSegment.id,
        ).limit(limit).offset(offset)
        rows = []
        try:
            rows = (await self.db.execute(statement)).mappings().all()
        except Exception:
            rows = []
        if rows:
            return [self._segment_response(row) for row in rows]
        return []

    async def get_segment(self, segment_id: int) -> RoadSegmentResponse | None:
        graph = await enrich_graph(await road_graph_store.get_graph(), self.db)
        for u, v, key, data in graph.edges(keys=True, data=True):
            if segment_id_for(u, v, key, data) == segment_id:
                geometry = graph_edge_geometry(graph, u, v, data)
                length = float(data.get("length", 0.0) or 0.0)
                travel_time = float(data.get("travel_time", 0.0) or 0.0)
                return RoadSegmentResponse(
                    id=segment_id,
                    osm_id=str(data.get("osmid")) if data.get("osmid") is not None else None,
                    name=self._as_text(data.get("name")),
                    road_class=self._as_text(data.get("highway")),
                    length_m=length,
                    travel_time_s=travel_time,
                    flood_risk_score=data.get("flood_risk_score"),
                    centrality_score=data.get("centrality_score"),
                    geometry=geometry,
                )

        statement = select(
            RoadSegment.id,
            RoadSegment.osm_id,
            RoadSegment.name,
            RoadSegment.road_class,
            RoadSegment.length_m,
            RoadSegment.travel_time_s,
            RoadSegment.flood_risk_score,
            RoadSegment.centrality_score,
            func.ST_AsGeoJSON(RoadSegment.geom).label("geometry"),
        ).where(RoadSegment.id == segment_id)
        try:
            row = (await self.db.execute(statement)).mappings().first()
            if row is not None:
                return self._segment_response(row)
        except Exception:
            pass
        return None

    async def get_critical_roads(self, top_n: int = 20) -> CriticalRoadsResponse:
        graph = await enrich_graph(await road_graph_store.get_graph(), self.db)
        if graph.number_of_edges() == 0:
            return CriticalRoadsResponse(roads=[])

        if graph.number_of_nodes() <= 2:
            edge_centrality: dict[tuple[Any, Any], float] = {}
        else:
            sample_count = min(100, graph.number_of_nodes())
            edge_centrality = nx.edge_betweenness_centrality(
                graph,
                k=sample_count if sample_count < graph.number_of_nodes() else None,
                weight="length",
                seed=42,
            )
        maximum = max(edge_centrality.values(), default=0.0)
        entries = []
        seen_segments: set[int] = set()
        for u, v, key, data in graph.edges(keys=True, data=True):
            segment_id = segment_id_for(u, v, key, data)
            if segment_id in seen_segments:
                continue
            seen_segments.add(segment_id)
            centrality = max(
                edge_centrality.get((u, v, key), edge_centrality.get((u, v), 0.0)),
                edge_centrality.get((v, u, key), edge_centrality.get((v, u), 0.0)),
            )
            normalized_centrality = centrality / maximum if maximum else 0.0
            risk = data.get("flood_risk_score")
            risk = float(risk) if risk is not None else None
            score = (
                0.5 * risk + 0.5 * normalized_centrality
                if risk is not None
                else normalized_centrality
            )
            entries.append(
                (
                    score,
                    segment_id,
                    data,
                    u,
                    v,
                    normalized_centrality,
                    risk,
                )
            )
        entries.sort(key=lambda item: (-item[0], item[1]))
        roads = []
        for rank, (score, segment_id, data, u, v, centrality, risk) in enumerate(
            entries[:top_n], start=1
        ):
            roads.append(
                CriticalRoadEntry(
                    rank=rank,
                    segment_id=segment_id,
                    name=self._as_text(data.get("name")),
                    composite_score=score,
                    flood_risk_score=risk,
                    centrality_score=centrality,
                    affected_origins=None,
                    hospital_impact=None,
                    geometry=graph_edge_geometry(graph, u, v, data),
                )
            )
        ranking_factors = ["betweenness_centrality"]
        risk_data_available = any(
            data.get("flood_risk_score") is not None
            for _, _, _, data in graph.edges(keys=True, data=True)
        )
        if risk_data_available:
            ranking_factors.insert(0, "flood_susceptibility")
        return CriticalRoadsResponse(
            roads=roads,
            ranking_factors=ranking_factors,
        )

    @staticmethod
    def _scenario_graph(graph: nx.MultiDiGraph, scenario: str) -> nx.MultiDiGraph:
        working = graph.copy()
        remove = [
            (u, v, key)
            for u, v, key, _ in select_scenario_edges(working, scenario)
        ]
        working.remove_edges_from(remove)
        return working

    @staticmethod
    def _nearest_node(graph: nx.MultiDiGraph, lat: float, lon: float) -> Any | None:
        if not graph.number_of_nodes():
            return None
        return min(
            graph.nodes,
            key=lambda node: (
                float(graph.nodes[node]["x"]) - lon
            ) ** 2 + (float(graph.nodes[node]["y"]) - lat) ** 2,
        )

    @staticmethod
    def _best_edge(
        graph: nx.MultiDiGraph, u: Any, v: Any, weight: str
    ) -> dict[str, Any]:
        alternatives = graph.get_edge_data(u, v)
        if not alternatives:
            raise nx.NetworkXNoPath(f"No edge from {u} to {v}")
        return min(
            alternatives.values(),
            key=lambda data: float(data.get(weight, math.inf)),
        )

    @staticmethod
    def _edge_key(graph: nx.MultiDiGraph, u: Any, v: Any, selected: dict[str, Any]) -> Any:
        return next((key for key, data in graph.get_edge_data(u, v).items() if data == selected), 0)

    @staticmethod
    def _distance_m(graph: nx.MultiDiGraph, u: Any, v: Any) -> float:
        lat1, lon1 = math.radians(float(graph.nodes[u]["y"])), math.radians(float(graph.nodes[u]["x"]))
        lat2, lon2 = math.radians(float(graph.nodes[v]["y"])), math.radians(float(graph.nodes[v]["x"]))
        delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
        angle = 2 * math.asin(
            math.sqrt(
                math.sin(delta_lat / 2) ** 2
                + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
            )
        )
        return 6_371_000 * angle

    @classmethod
    def _graph_segments(
        cls, graph: nx.MultiDiGraph, min_risk_score: float
    ) -> list[RoadSegmentResponse]:
        segments = []
        seen_segments: set[int] = set()
        for u, v, key, data in graph.edges(keys=True, data=True):
            segment_id = segment_id_for(u, v, key, data)
            if segment_id in seen_segments:
                continue
            seen_segments.add(segment_id)
            risk = data.get("flood_risk_score")
            if risk is None and min_risk_score > 0:
                continue
            if risk is not None and float(risk) < min_risk_score:
                continue
            length = float(data.get("length", 0.0) or 0.0)
            segments.append(
                RoadSegmentResponse(
                    id=segment_id,
                    osm_id=str(data.get("osmid")) if data.get("osmid") is not None else None,
                    name=cls._as_text(data.get("name")),
                    road_class=cls._as_text(data.get("highway")),
                    length_m=length,
                    travel_time_s=float(data.get("travel_time", 0.0) or 0.0),
                    flood_risk_score=risk,
                    centrality_score=data.get("centrality_score"),
                    geometry=graph_edge_geometry(graph, u, v, data),
                )
            )
        segments.sort(key=lambda segment: (-(segment.flood_risk_score or 0.0), segment.id))
        return segments

    @staticmethod
    def _segment_response(row: Any) -> RoadSegmentResponse:
        geometry = row["geometry"]
        if isinstance(geometry, str):
            geometry = json.loads(geometry)
        return RoadSegmentResponse(
            id=row["id"],
            osm_id=row["osm_id"],
            name=row["name"],
            road_class=row["road_class"],
            length_m=row["length_m"],
            travel_time_s=row["travel_time_s"],
            flood_risk_score=row["flood_risk_score"],
            centrality_score=row["centrality_score"],
            geometry=geometry,
        )

    @staticmethod
    def _as_text(value: Any) -> str | None:
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        return str(value) if value is not None else None
