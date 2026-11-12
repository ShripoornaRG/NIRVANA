"""
Pydantic schemas for Accessibility Analysis API.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AccessibilityRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    scenario: Literal[
        "normal",
        "mild",
        "moderate",
        "severe",
        "rain_50",
        "rain_100",
        "rain_150",
        "rain_200",
    ] = "normal"
    facility_type: str = Field("hospital", description="hospital | fire_station | clinic")
    travel_time_threshold_s: float = Field(
        900.0, gt=0, description="Travel time threshold in seconds (default 15 min)"
    )


class OriginAccessibility(BaseModel):
    origin_id: int
    lat: float
    lon: float
    nearest_facility_id: int | None
    travel_time_s: float | None
    reachable: bool


class AccessibilityResult(BaseModel):
    scenario: str
    facility_type: str
    origins: list[OriginAccessibility]
    summary: dict[str, Any] = Field(
        description="avg_travel_time_s, unreachable_count, pct_within_threshold, …"
    )


class ScenarioAccessibilitySummary(BaseModel):
    scenario: str
    avg_travel_time_s: float | None
    unreachable_count: int
    pct_within_threshold: float | None
    hospital_count_accessible: int


class AccessibilitySummary(BaseModel):
    facility_type: str
    scenarios: list[ScenarioAccessibilitySummary]
