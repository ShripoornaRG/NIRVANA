"""
Map Service
───────────
Responsible for fetching geographical layer data from PostGIS and
returning it as GeoJSON FeatureCollections.

Implementation notes
────────────────────
• Each layer is stored as a PostGIS table (geometry column in EPSG:4326).
• The `get_layer` method dispatches to per-layer helper methods.
• Bounding-box filtering uses PostGIS ST_Within / ST_Intersects.
• When the database is not yet populated, stub data is returned so that
  the API can be tested end-to-end without a populated database.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.map_layers import GeoJSONFeature, GeoJSONFeatureCollection, GeoJSONGeometry


class MapService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Public interface ──────────────────────────────────────────────────────

    async def get_layer(
        self,
        layer_id: str,
        bbox: str | None = None,
    ) -> GeoJSONFeatureCollection:
        """Fetch the requested layer, optionally clipped to a bounding box."""
        # TODO: replace stubs with real PostGIS queries
        dispatch = {
            "flood_locations": self._flood_locations,
            "roads": self._roads,
            "stormwater_drains": self._stormwater_drains,
            "water_bodies": self._water_bodies,
            "facilities": self._facilities,
            "elevation_zones": self._elevation_zones,
            "land_use": self._land_use,
        }
        handler = dispatch.get(layer_id)
        if handler is None:
            return GeoJSONFeatureCollection()
        return await handler(bbox=bbox)

    async def get_facilities(
        self,
        facility_type: str | None = None,
    ) -> GeoJSONFeatureCollection:
        """Return essential-service facilities, optionally filtered by type."""
        # TODO: query the `facilities` PostGIS table with optional type filter
        return await self._facilities(bbox=None, facility_type=facility_type)

    # ── Per-layer stub helpers ────────────────────────────────────────────────
    # Replace each TODO with an actual SQLAlchemy / GeoAlchemy2 query.

    async def _flood_locations(self, bbox: str | None = None, **_: Any) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), * FROM flood_locations
              [WHERE ST_Intersects(geom, ST_MakeEnvelope(…))]
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)

    async def _roads(self, bbox: str | None = None, **_: Any) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), osm_id, name, highway FROM roads
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)

    async def _stormwater_drains(self, bbox: str | None = None, **_: Any) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), drain_id, type FROM stormwater_drains
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)

    async def _water_bodies(self, bbox: str | None = None, **_: Any) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), name, water_type FROM water_bodies
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)

    async def _facilities(
        self,
        bbox: str | None = None,
        facility_type: str | None = None,
        **_: Any,
    ) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), name, type FROM facilities
              [WHERE type = :facility_type]
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)

    async def _elevation_zones(self, bbox: str | None = None, **_: Any) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), elevation_class FROM elevation_zones
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)

    async def _land_use(self, bbox: str | None = None, **_: Any) -> GeoJSONFeatureCollection:
        """
        TODO: SELECT ST_AsGeoJSON(geom), land_class FROM land_use
        """
        return GeoJSONFeatureCollection(features=[], total_count=0)
