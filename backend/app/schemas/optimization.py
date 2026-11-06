"""
Pydantic schemas for Optimization API.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Intervention(BaseModel):
    id: int
    name: str
    description: str
    estimated_cost_inr: float
    expected_benefit: str
    target_segment_ids: list[int] = Field(default_factory=list)


class InterventionCatalogueResponse(BaseModel):
    interventions: list[Intervention]


class InterventionCreate(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    estimated_cost_inr: float = Field(..., gt=0)
    expected_benefit: str | None = None
    target_segment_ids: list[int] = Field(default_factory=list)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def require_coordinate_pair(self) -> "InterventionCreate":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat and lon must be supplied together.")
        if any(segment_id < 1 for segment_id in self.target_segment_ids):
            raise ValueError("target_segment_ids must be positive road-segment IDs.")
        if len(set(self.target_segment_ids)) != len(self.target_segment_ids):
            raise ValueError("target_segment_ids must not contain duplicates.")
        return self


class OptimizationRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    budget_inr: float = Field(..., gt=0, description="Total available budget in INR")
    algorithm: Literal["greedy", "ilp"] = "greedy"
    objective: Literal[
        "minimize_travel_time",
        "maximize_reachable_origins",
        "minimize_disconnected_origins",
    ] = "maximize_reachable_origins"
    scenario: Literal["mild", "moderate", "severe"] = "moderate"


class OptimizationResult(BaseModel):
    selected_interventions: list[Intervention]
    total_cost_inr: float
    expected_improvement: dict[str, Any] = Field(
        description="Accessibility improvement metrics after applying interventions"
    )
    algorithm_used: str
    budget_utilization_pct: float
