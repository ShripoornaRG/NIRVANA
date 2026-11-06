"""
Pydantic schemas for map-layer API requests / responses.
All geographic data is returned as RFC 7946 GeoJSON.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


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


class MapLayerImportRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)

    source: str = Field(..., min_length=1, max_length=255)
    license: str = Field(..., min_length=1, max_length=100)
    features: list[GeoJSONFeature] = Field(..., min_length=1, max_length=10000)


class MapLayerImportResponse(BaseModel):
    layer_id: str
    imported_count: int


# ---------------------------------------------------------------------------
# Layer catalogue
# ---------------------------------------------------------------------------


class LayerInfo(BaseModel):
    id: str
    label: str
    type: Literal["point", "line", "polygon"]


class LayerListResponse(BaseModel):
    layers: list[LayerInfo]
