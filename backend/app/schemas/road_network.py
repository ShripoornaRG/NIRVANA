"""
Pydantic schemas for Road-Network API.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Graph summary
# ---------------------------------------------------------------------------


class GraphSummaryResponse(BaseModel):
    node_count: int
    edge_count: int
    connected_components: int
    largest_component_nodes: int
    total_road_length_km: float
    average_node_degree: float
    crs: str = Field("EPSG:4326", description="Coordinate reference system")


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


class LatLon(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class RouteRequest(BaseModel):
    origin: LatLon
    destination: LatLon
    weight: Literal["length", "travel_time"] = "travel_time"
    scenario: Literal["normal", "mild", "moderate", "severe"] = "normal"


class RouteResponse(BaseModel):
    geometry: dict[str, Any]  # GeoJSON LineString
    total_length_m: float
    total_travel_time_s: float
    node_count: int
    edges: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Edge details (segment id, length, road class, …)",
    )


# ---------------------------------------------------------------------------
# Road segments
# ---------------------------------------------------------------------------


class RoadSegmentResponse(BaseModel):
    id: int
    osm_id: str | None = None
    name: str | None = None
    road_class: str | None = None
    length_m: float
    travel_time_s: float
    flood_risk_score: float = Field(..., ge=0.0, le=1.0)
    centrality_score: float | None = None
    geometry: dict[str, Any]  # GeoJSON LineString


# ---------------------------------------------------------------------------
# Critical roads
# ---------------------------------------------------------------------------


class CriticalRoadEntry(BaseModel):
    rank: int
    segment_id: int
    name: str | None
    composite_score: float
    flood_risk_score: float
    centrality_score: float
    affected_origins: int
    hospital_impact: float
    geometry: dict[str, Any]


class CriticalRoadsResponse(BaseModel):
    roads: list[CriticalRoadEntry]
    ranking_factors: list[str] = Field(
        default=[
            "flood_susceptibility",
            "betweenness_centrality",
            "hospital_accessibility_impact",
            "affected_origins",
            "alternative_route_availability",
        ]
    )
