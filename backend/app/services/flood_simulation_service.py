"""Flood-related road closure and travel-time penalty simulations."""

from __future__ import annotations

import asyncio
from typing import Any

import networkx as nx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.road_graph import (
    graph_edge_geometry,
    road_graph_store,
    segment_id_for,
    select_scenario_edges,
)
from app.models.models import Facility, ScenarioResultRecord
from app.schemas.flood_simulation import (
    DisruptedSegment,
    SimulationMetrics,
    SimulationRequest,
    SimulationResult,
)
from app.services.graph_data_service import enrich_graph
from app.services.road_network_service import RoadNetworkService


class FloodSimulationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def run_simulation(self, request: SimulationRequest) -> SimulationResult | None:
        graph = await enrich_graph(await road_graph_store.get_graph(), self.db)
        if graph.number_of_nodes() == 0:
            return None

        baseline = graph.copy()
        disrupted = graph.copy()
        selected: dict[int, tuple[int, int, Any, dict[str, Any]]] = {}
        if request.scenario == "custom":
            available = {
                segment_id_for(u, v, key, data): (u, v, key, data)
                for u, v, key, data in graph.edges(keys=True, data=True)
            }
            missing = sorted(
                {item.segment_id for item in request.custom_disruptions} - available.keys()
            )
            if missing:
                raise ValueError(f"Unknown road segment IDs: {missing}")
            selected = {
                segment_id: available[segment_id]
                for segment_id in {item.segment_id for item in request.custom_disruptions}
            }
            self._apply_custom_disruptions(disrupted, request.custom_disruptions)
        else:
            scenario_edges = select_scenario_edges(graph, request.scenario)
            selected = {
                segment_id_for(u, v, key, data): (u, v, key, data)
                for u, v, key, data in scenario_edges
            }
            disrupted.remove_edges_from(
                (u, v, key) for u, v, key, _ in scenario_edges
            )

        pairs = self._sample_pairs(graph)
        baseline_metrics, scenario_metrics, affected_routes = await asyncio.to_thread(
            self._compare_graphs, baseline, disrupted, pairs
        )
        hospital_accessibility_pct, unreachable_origins = await self._hospital_accessibility(
            graph, disrupted
        )
        disconnected_nodes = self._disconnected_node_count(disrupted)
        result_metrics = SimulationMetrics(
            total_disrupted_segments=len(selected),
            disconnected_nodes=disconnected_nodes,
            average_travel_time_increase_s=self._delta(
                scenario_metrics["travel_time"], baseline_metrics["travel_time"]
            ),
            average_distance_increase_m=self._delta(
                scenario_metrics["distance"], baseline_metrics["distance"]
            ),
            hospital_accessibility_pct=hospital_accessibility_pct,
            unreachable_origins=unreachable_origins,
        )
        disrupted_features = [
            {
                "type": "Feature",
                "geometry": graph_edge_geometry(graph, u, v, data),
                "properties": {
                    "segment_id": segment_id,
                    "osm_id": data.get("osmid"),
                    "name": RoadNetworkService._as_text(data.get("name")),
                    "risk_score": data.get("flood_risk_score"),
                },
            }
            for segment_id, (u, v, _, data) in sorted(selected.items())
        ]
        result = SimulationResult(
            scenario_id=request.scenario,
            metrics=result_metrics,
            disrupted_segments=disrupted_features,
            alternative_routes=affected_routes[:10],
            comparison_vs_normal={
                "average_travel_time_increase_s": result_metrics.average_travel_time_increase_s,
                "average_distance_increase_m": result_metrics.average_distance_increase_m,
                "additional_unreachable_pairs": float(
                    scenario_metrics["unreachable"] - baseline_metrics["unreachable"]
                ),
            },
        )
        try:
            await self.db.merge(
                ScenarioResultRecord(
                    scenario_id=result.scenario_id,
                    results=result.model_dump(mode="json"),
                )
            )
            await self.db.commit()
        except Exception:
            pass
        return result

    async def compare_predefined_scenarios(self) -> list[SimulationResult]:
        from app.schemas.flood_simulation import SimulationRequest as SR

        results = []
        for scenario_id in ("normal", "mild", "moderate", "severe"):
            result = await self.run_simulation(SR(scenario=scenario_id))
            if result is not None:
                results.append(result)
        return results

    @staticmethod
    def _apply_custom_disruptions(
        graph: nx.MultiDiGraph, disruptions: list[DisruptedSegment]
    ) -> None:
        by_id = {item.segment_id: item for item in disruptions}
        for u, v, key, data in list(graph.edges(keys=True, data=True)):
            item = by_id.get(segment_id_for(u, v, key, data))
            if item is None:
                continue
            if item.disruption_type == "full_closure":
                graph.remove_edge(u, v, key)
            else:
                data["travel_time"] = float(data.get("travel_time", 0.0)) * item.travel_time_multiplier

    @staticmethod
    def _sample_pairs(
        graph: nx.MultiDiGraph, limit: int = 30
    ) -> list[tuple[Any, Any]]:
        nodes = sorted(graph.nodes, key=repr)
        if len(nodes) < 2:
            return []
        sample_count = min(limit, len(nodes))
        origins = [nodes[index * len(nodes) // sample_count] for index in range(sample_count)]
        offset = max(1, len(nodes) // 2)
        return [
            (origin, nodes[(index * len(nodes) // sample_count + offset) % len(nodes)])
            for index, origin in enumerate(origins)
            if origin != nodes[(index * len(nodes) // sample_count + offset) % len(nodes)]
        ]

    @classmethod
    def _compare_graphs(
        cls,
        baseline: nx.MultiDiGraph,
        disrupted: nx.MultiDiGraph,
        pairs: list[tuple[Any, Any]],
    ) -> tuple[dict[str, float], dict[str, float], list[dict[str, Any]]]:
        baseline_times: list[float] = []
        baseline_distances: list[float] = []
        scenario_times: list[float] = []
        scenario_distances: list[float] = []
        unreachable = 0
        alternatives = []
        for origin, destination in pairs:
            base_time = cls._path_cost(baseline, origin, destination, "travel_time")
            base_distance = cls._path_cost(baseline, origin, destination, "length")
            if base_time is None or base_distance is None:
                continue
            baseline_times.append(base_time[0])
            baseline_distances.append(base_distance[0])
            changed_time = cls._path_cost(disrupted, origin, destination, "travel_time")
            changed_distance = cls._path_cost(disrupted, origin, destination, "length")
            if changed_time is None or changed_distance is None:
                unreachable += 1
                alternatives.append(
                    {
                        "origin_node": str(origin),
                        "destination_node": str(destination),
                        "reachable": False,
                        "geometry": None,
                    }
                )
                continue
            scenario_times.append(changed_time[0])
            scenario_distances.append(changed_distance[0])
            if changed_time[0] > base_time[0]:
                alternatives.append(
                    {
                        "origin_node": str(origin),
                        "destination_node": str(destination),
                        "reachable": True,
                        "travel_time_s": changed_time[0],
                        "geometry": changed_time[1],
                    }
                )
        baseline_metrics = {
            "travel_time": cls._mean(baseline_times),
            "distance": cls._mean(baseline_distances),
            "unreachable": 0.0,
        }
        scenario_metrics = {
            "travel_time": cls._mean(scenario_times),
            "distance": cls._mean(scenario_distances),
            "unreachable": float(unreachable),
        }
        return baseline_metrics, scenario_metrics, alternatives

    @staticmethod
    def _path_cost(
        graph: nx.MultiDiGraph, origin: Any, destination: Any, weight: str
    ) -> tuple[float, dict[str, Any]] | None:
        try:
            path = nx.shortest_path(graph, origin, destination, weight=weight)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None
        total = 0.0
        coords: list[tuple[float, float]] = []
        for u, v in zip(path, path[1:]):
            edges = graph.get_edge_data(u, v)
            data = min(edges.values(), key=lambda edge: float(edge.get(weight, float("inf"))))
            total += float(data.get(weight, 0.0) or 0.0)
            edge_geometry = graph_edge_geometry(graph, u, v, data)
            points = [tuple(point) for point in edge_geometry["coordinates"]]
            if coords and points and coords[-1] == points[0]:
                points = points[1:]
            coords.extend(points)
        return total, {"type": "LineString", "coordinates": coords}

    async def _hospital_accessibility(
        self, baseline: nx.MultiDiGraph, disrupted: nx.MultiDiGraph
    ) -> tuple[float | None, int]:
        facilities = []
        try:
            statement = select(func.ST_X(Facility.geom), func.ST_Y(Facility.geom)).where(
                Facility.facility_type == "hospital"
            )
            facilities = (await self.db.execute(statement)).all()
        except Exception:
            facilities = []

        if not facilities:
            from app.services.seed_service import HOSPITALS
            facilities = [(lon, lat) for _, lat, lon, _ in HOSPITALS]

        facility_nodes = [
            RoadNetworkService._nearest_node(baseline, float(lat), float(lon))
            for lon, lat in facilities
            if lon is not None and lat is not None
        ]
        origins = sorted(baseline.nodes, key=repr)
        origins = origins[:: max(1, len(origins) // 30)][:30]
        if not origins or not facility_nodes:
            return None, 0
        reachable = 0
        for origin in origins:
            if any(
                nx.has_path(disrupted, origin, facility)
                for facility in facility_nodes
                if facility in disrupted
            ):
                reachable += 1
        unreachable = len(origins) - reachable
        return reachable / len(origins) * 100, unreachable

    @staticmethod
    def _disconnected_node_count(graph: nx.MultiDiGraph) -> int:
        if not graph.number_of_nodes():
            return 0
        largest = max((len(component) for component in nx.weakly_connected_components(graph)), default=0)
        return graph.number_of_nodes() - largest

    @staticmethod
    def _mean(values: list[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    @staticmethod
    def _delta(scenario: float, baseline: float) -> float:
        return max(0.0, scenario - baseline)
