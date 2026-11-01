"""
Pydantic schemas for Optimization API.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Intervention(BaseModel):
    id: int
    name: str
    description: str
    estimated_cost_inr: float
    expected_benefit: str
    target_segment_ids: list[int] = Field(default_factory=list)


class InterventionCatalogueResponse(BaseModel):
    interventions: list[Intervention]


class OptimizationRequest(BaseModel):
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
