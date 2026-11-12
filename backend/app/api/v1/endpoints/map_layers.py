"""
Map Layers endpoints  (Section 4.1 of README)
──────────────────────────────────────────────
Serves GeoJSON layers for the interactive Bengaluru flood-risk map:
  • Flood-prone locations
  • Road network
  • Stormwater drains
  • Water bodies / lakes
  • Essential facilities (hospitals, fire stations, …)
  • Elevation / low-lying zones
  • Land-use / land-cover
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_data_admin
from app.core.database import get_db
from app.schemas.map_layers import (
    GeoJSONFeatureCollection,
    LayerListResponse,
    MapLayerImportRequest,
    MapLayerImportResponse,
)
from app.services.map_service import MapService
from app.services.map_data_service import MapDataService

router = APIRouter()


# ---------------------------------------------------------------------------
# Layer catalogue
# ---------------------------------------------------------------------------

AVAILABLE_LAYERS: list[str] = [
    "flood_locations",
    "roads",
    "stormwater_drains",
    "water_bodies",
    "facilities",
    "interventions",
    "elevation_zones",
    "land_use",
    "susceptibility",
]


@router.get(
    "/layers",
    response_model=LayerListResponse,
    summary="List available map layers",
)
async def list_layers() -> LayerListResponse:
    """Return the names and descriptions of all available geographical layers."""
    return LayerListResponse(
        layers=[
            {"id": "flood_locations", "label": "Flood-Prone Locations", "type": "point"},
            {"id": "roads", "label": "Road Network", "type": "line"},
            {"id": "stormwater_drains", "label": "Stormwater Drains", "type": "line"},
            {"id": "water_bodies", "label": "Water Bodies & Lakes", "type": "polygon"},
            {"id": "facilities", "label": "Essential Facilities", "type": "point"},
            {"id": "interventions", "label": "Candidate Interventions", "type": "point"},
            {"id": "elevation_zones", "label": "Elevation / Low-Lying Zones", "type": "polygon"},
            {"id": "land_use", "label": "Land-Use & Land-Cover", "type": "polygon"},
            {"id": "susceptibility", "label": "ML Flood Susceptibility Grid", "type": "polygon"},
        ]
    )


@router.get(
    "/layers/{layer_id}",
    response_model=GeoJSONFeatureCollection,
    summary="Fetch a geographical layer as GeoJSON",
)
async def get_layer(
    layer_id: Literal[
        "flood_locations",
        "roads",
        "stormwater_drains",
        "water_bodies",
        "facilities",
        "interventions",
        "elevation_zones",
        "land_use",
        "susceptibility",
    ],
    bbox: Annotated[
        str | None,
        Query(
            description=(
                "Optional bounding box filter: "
                "lat_min,lon_min,lat_max,lon_max  e.g. 12.9,77.5,13.0,77.6"
            )
        ),
    ] = None,
    db: AsyncSession = Depends(get_db),
) -> GeoJSONFeatureCollection:
    """
    Return a GeoJSON FeatureCollection for the requested layer.
    Pass a `bbox` query parameter to spatially clip the result.
    """
    service = MapService(db)
    try:
        return await service.get_layer(layer_id, bbox=bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/flood-locations",
    response_model=GeoJSONFeatureCollection,
    summary="Historically reported flood-prone locations",
)
async def get_flood_locations(
    db: AsyncSession = Depends(get_db),
) -> GeoJSONFeatureCollection:
    """Shortcut endpoint for the flood-location point layer."""
    service = MapService(db)
    return await service.get_layer("flood_locations")


@router.get(
    "/facilities",
    response_model=GeoJSONFeatureCollection,
    summary="Hospitals, fire stations and essential facilities",
)
async def get_facilities(
    facility_type: Annotated[
        str | None,
        Query(description="Filter by type: hospital | fire_station | clinic | police"),
    ] = None,
    bbox: Annotated[
        str | None,
        Query(description="Optional bbox: lat_min,lon_min,lat_max,lon_max"),
    ] = None,
    db: AsyncSession = Depends(get_db),
) -> GeoJSONFeatureCollection:
    """Return essential-service facility locations, optionally filtered by type."""
    service = MapService(db)
    try:
        return await service.get_facilities(facility_type=facility_type, bbox=bbox)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post(
    "/layers/{layer_id}/import",
    response_model=MapLayerImportResponse,
    summary="Append a validated GeoJSON dataset to PostGIS",
)
async def import_layer(
    layer_id: str,
    body: MapLayerImportRequest,
    _: None = Depends(require_data_admin),
    db: AsyncSession = Depends(get_db),
) -> MapLayerImportResponse:
    """Import up to 10,000 GeoJSON features with source and license metadata."""
    service = MapDataService(db)
    try:
        imported_count = await service.import_layer(layer_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MapLayerImportResponse(
        layer_id=layer_id,
        imported_count=imported_count,
    )
