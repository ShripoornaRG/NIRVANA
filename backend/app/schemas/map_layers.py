"""
Pydantic schemas for map-layer API requests / responses.
All geographic data is returned as RFC 7946 GeoJSON.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# GeoJSON primitives
# ---------------------------------------------------------------------------


class GeoJSONGeometry(BaseModel):
    type: str
    coordinates: Any


class GeoJSONFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONGeometry
    properties: dict[str, Any] = Field(default_factory=dict)


class GeoJSONFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[GeoJSONFeature] = Field(default_factory=list)
    total_count: int = Field(0, description="Total number of features (before pagination)")


# ---------------------------------------------------------------------------
# Layer catalogue
# ---------------------------------------------------------------------------


class LayerInfo(BaseModel):
    id: str
    label: str
    type: Literal["point", "line", "polygon"]


class LayerListResponse(BaseModel):
    layers: list[LayerInfo]
