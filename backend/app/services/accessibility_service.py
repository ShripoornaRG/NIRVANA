"""Network-based access analysis for representative origins and facilities."""

from __future__ import annotations

import asyncio
from typing import Any

import networkx as nx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.road_graph import road_graph_store
from app.models.models import Facility
from app.schemas.accessibility import (
    AccessibilityRequest,
    AccessibilityResult,
    AccessibilitySummary,
    OriginAccessibility,
    ScenarioAccessibilitySummary,
)
from app.services.graph_data_service import enrich_graph
from app.services.road_network_service import RoadNetworkService


_SCENARIOS = ("normal", "mild", "moderate", "severe")
_FACILITY_TYPES = {"hospital", "clinic", "fire_station", "police", "emergency_service"}


class AccessibilityService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def analyze(self, request: AccessibilityRequest) -> AccessibilityResult:
        facility_type = request.facility_type.strip().lower()
        if facility_type not in _FACILITY_TYPES:
            raise ValueError(f"Unsupported facility_type: {request.facility_type}")

        graph = await enrich_graph(await road_graph_store.get_graph(), self.db)
        facilities = await self._load_facilities(facility_type)
        if graph.number_of_nodes() == 0 or not facilities:
            return AccessibilityResult(
                scenario=request.scenario,
                facility_type=facility_type,
                origins=[],
                summary={
                    "data_available": False,
                    "avg_travel_time_s": None,
                    "unreachable_count": 0,
                    "pct_within_threshold": None,
                    "accessible_facility_count": 0,
                    "facility_count": len(facilities),
                    "origin_source": "sampled_road_graph_nodes",
                },
            )

        scenario_graph = RoadNetworkService._scenario_graph(graph, request.scenario)
        facility_nodes = [
            (facility_id, RoadNetworkService._nearest_node(graph, lat, lon))
            for facility_id, lat, lon in facilities
        ]
        origins = self._sample_origins(graph, 100)
        results, summary = await asyncio.to_thread(
            self._calculate,
            graph,
            scenario_graph,
            origins,
            facility_nodes,
            request.travel_time_threshold_s,
        )
        return AccessibilityResult(
            scenario=request.scenario,
            facility_type=facility_type,
            origins=results,
            summary={
                "data_available": True,
                **summary,
                "facility_count": len(facilities),
                "origin_source": "evenly_sampled_road_graph_nodes",
            },
        )

    async def summary_across_scenarios(
        self, facility_type: str = "hospital"
    ) -> AccessibilitySummary:
        summaries = []
        for scenario in _SCENARIOS:
            result = await self.analyze(
                AccessibilityRequest(scenario=scenario, facility_type=facility_type)
            )
            summary = result.summary
            summaries.append(
                ScenarioAccessibilitySummary(
                    scenario=scenario,
                    avg_travel_time_s=summary["avg_travel_time_s"],
                    unreachable_count=summary["unreachable_count"],
                    pct_within_threshold=summary["pct_within_threshold"],
                    hospital_count_accessible=summary["accessible_facility_count"],
                )
            )
        return AccessibilitySummary(
            facility_type=facility_type,
            scenarios=summaries,
        )

    async def _load_facilities(self, facility_type: str) -> list[tuple[int, float, float]]:
        try:
            statement = select(
                Facility.id,
                func.ST_Y(Facility.geom).label("lat"),
                func.ST_X(Facility.geom).label("lon"),
            ).where(Facility.facility_type == facility_type)
            rows = (await self.db.execute(statement)).all()
            if rows:
                return [
                    (int(row[0]), float(row[1]), float(row[2]))
                    for row in rows
                    if row[1] is not None and row[2] is not None
                ]
        except Exception:
            pass
        from app.services.seed_service import HOSPITALS
        return [
            (idx, lat, lon)
            for idx, (_, lat, lon, _) in enumerate(HOSPITALS, start=1)
        ]

    @staticmethod
    def _sample_origins(graph: nx.MultiDiGraph, limit: int) -> list[Any]:
        nodes = sorted(graph.nodes, key=repr)
        if len(nodes) <= limit:
            return nodes
        return [nodes[index * len(nodes) // limit] for index in range(limit)]

    @staticmethod
    def _calculate(
        baseline: nx.MultiDiGraph,
        graph: nx.MultiDiGraph,
        origins: list[Any],
        facilities: list[tuple[int, Any]],
        threshold: float,
    ) -> tuple[list[OriginAccessibility], dict[str, Any]]:
        facility_nodes = [(facility_id, node) for facility_id, node in facilities if node in graph]
        rows = []
        times = []
        accessible_facilities: set[int] = set()
        within_threshold = 0
        unreachable_count = 0
        for origin_id, node in enumerate(origins, start=1):
            try:
                costs = nx.single_source_dijkstra_path_length(
                    graph, node, weight="travel_time"
                )
            except nx.NodeNotFound:
                costs = {}
            reachable = [
                (costs[facility_node], facility_id)
                for facility_id, facility_node in facility_nodes
                if facility_node in costs
            ]
            if not reachable:
                unreachable_count += 1
                rows.append(
                    OriginAccessibility(
                        origin_id=origin_id,
                        lat=float(baseline.nodes[node]["y"]),
                        lon=float(baseline.nodes[node]["x"]),
                        nearest_facility_id=None,
                        travel_time_s=None,
                        reachable=False,
                    )
                )
                continue
            travel_time, facility_id = min(reachable)
            times.append(travel_time)
            accessible_facilities.update(
                candidate_id
                for cost, candidate_id in reachable
                if cost <= threshold
            )
            if travel_time <= threshold:
                within_threshold += 1
            rows.append(
                OriginAccessibility(
                    origin_id=origin_id,
                    lat=float(baseline.nodes[node]["y"]),
                    lon=float(baseline.nodes[node]["x"]),
                    nearest_facility_id=facility_id,
                    travel_time_s=travel_time,
                    reachable=True,
                )
            )
        return rows, {
            "avg_travel_time_s": sum(times) / len(times) if times else None,
            "unreachable_count": unreachable_count,
            "pct_within_threshold": (
                within_threshold / len(origins) * 100 if origins else None
            ),
            "accessible_facility_count": len(accessible_facilities),
            "total_origins": len(origins),
        }
