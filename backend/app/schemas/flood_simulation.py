"""
Pydantic schemas for Flood Simulation API.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Scenario catalogue
# ---------------------------------------------------------------------------


class ScenarioInfo(BaseModel):
    id: str
    label: str
    description: str
    disruption_fraction: float


class ScenarioListResponse(BaseModel):
    scenarios: list[ScenarioInfo]


# ---------------------------------------------------------------------------
# Simulation request
# ---------------------------------------------------------------------------


class DisruptedSegment(BaseModel):
    """A road segment to disrupt and how to disrupt it."""
    segment_id: int
    disruption_type: Literal["full_closure", "travel_time_penalty"] = "full_closure"
    travel_time_multiplier: float = Field(
        5.0,
        ge=1.0,
        description="Cost multiplier applied when disruption_type is travel_time_penalty",
    )


class SimulationRequest(BaseModel):
    scenario: Literal[
        "normal",
        "mild",
        "moderate",
        "severe",
        "custom",
        "rain_50",
        "rain_100",
        "rain_150",
        "rain_200",
    ] = "mild"
    custom_disruptions: list[DisruptedSegment] = Field(
        default_factory=list,
        description="Required when scenario='custom'; list of manually chosen segments.",
    )


# ---------------------------------------------------------------------------
# Simulation result
# ---------------------------------------------------------------------------


class SimulationMetrics(BaseModel):
    total_disrupted_segments: int
    disconnected_nodes: int
    average_travel_time_increase_s: float
    average_distance_increase_m: float
    hospital_accessibility_pct: float | None = Field(
        None, description="Percentage of sampled road nodes that can still reach a hospital; null when facility data is unavailable"
    )
    unreachable_origins: int


class SimulationResult(BaseModel):
    scenario_id: str
    metrics: SimulationMetrics
    disrupted_segments: list[dict[str, Any]] = Field(
        description="GeoJSON features of disrupted road segments"
    )
    alternative_routes: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Suggested alternative routes (GeoJSON LineStrings)",
    )
    comparison_vs_normal: dict[str, float] = Field(
        default_factory=dict,
        description="Delta values compared to the normal scenario",
    )
