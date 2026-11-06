"""Request and response models for point-based geospatial analysis."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PointAnalysisRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radius_m: float = Field(1000, gt=0, le=10000)


class PointAnalysisResponse(BaseModel):
    lat: float
    lon: float
    radius_m: float
    nearby_flood_locations: int
    nearest_drain_distance_m: float | None
    nearest_water_body_distance_m: float | None
    elevation_m: float | None
    elevation_class: str | None
    land_class: str | None
    data_availability: dict[str, bool]
    notes: list[str]
