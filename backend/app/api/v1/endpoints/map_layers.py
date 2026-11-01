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

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.map_layers import (
    GeoJSONFeatureCollection,
    LayerListResponse,
)
from app.services.map_service import MapService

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
    "elevation_zones",
    "land_use",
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
            {"id": "elevation_zones", "label": "Elevation / Low-Lying Zones", "type": "polygon"},
            {"id": "land_use", "label": "Land-Use & Land-Cover", "type": "polygon"},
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
        "elevation_zones",
        "land_use",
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
    return await service.get_layer(layer_id, bbox=bbox)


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
    db: AsyncSession = Depends(get_db),
) -> GeoJSONFeatureCollection:
    """Return essential-service facility locations, optionally filtered by type."""
    service = MapService(db)
    return await service.get_facilities(facility_type=facility_type)
