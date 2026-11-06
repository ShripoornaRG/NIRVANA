"""PostGIS spatial overlays and distance-to-feature analysis."""

from __future__ import annotations

from sqlalchemy import cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2 import Geography

from app.models.models import (
    ElevationZone,
    FloodLocation,
    LandUse,
    StormwaterDrain,
    WaterBody,
)
from app.schemas.geospatial import PointAnalysisRequest, PointAnalysisResponse


class GeospatialService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def analyze_point(
        self, request: PointAnalysisRequest
    ) -> PointAnalysisResponse:
        point = func.ST_SetSRID(
            func.ST_MakePoint(request.lon, request.lat), 4326
        )
        point_geography = cast(point, Geography(srid=4326))

        flood_count = await self.db.scalar(
            select(func.count(FloodLocation.id)).where(
                func.ST_DWithin(
                    cast(FloodLocation.geom, Geography(srid=4326)),
                    point_geography,
                    request.radius_m,
                )
            )
        )
        drain_distance = await self._nearest_distance(
            StormwaterDrain.geom, point_geography
        )
        water_distance = await self._nearest_distance(
            WaterBody.geom, point_geography
        )
        elevation = (
            await self.db.execute(
                select(ElevationZone.elevation_m, ElevationZone.elevation_class)
                .where(func.ST_Intersects(ElevationZone.geom, point))
                .limit(1)
            )
        ).first()
        land_class = await self.db.scalar(
            select(LandUse.land_class)
            .where(func.ST_Intersects(LandUse.geom, point))
            .limit(1)
        )
        elevation_m = float(elevation[0]) if elevation and elevation[0] is not None else None
        elevation_class = elevation[1] if elevation else None
        notes = [
            "Distances are geodesic distances to the nearest imported feature.",
            "Rainfall and slope are unavailable until suitable validated raster datasets are ingested.",
            "This spatial analysis does not generate or imply an ML susceptibility score.",
        ]
        return PointAnalysisResponse(
            lat=request.lat,
            lon=request.lon,
            radius_m=request.radius_m,
            nearby_flood_locations=int(flood_count or 0),
            nearest_drain_distance_m=drain_distance,
            nearest_water_body_distance_m=water_distance,
            elevation_m=elevation_m,
            elevation_class=elevation_class,
            land_class=land_class,
            data_availability={
                "historical_flood_locations": True,
                "stormwater_drains": drain_distance is not None,
                "water_bodies": water_distance is not None,
                "elevation": elevation is not None,
                "land_use": land_class is not None,
                "rainfall": False,
                "slope": False,
            },
            notes=notes,
        )

    async def _nearest_distance(self, geometry, point_geography) -> float | None:
        distance = func.ST_Distance(
            cast(geometry, Geography(srid=4326)),
            point_geography,
        )
        result = await self.db.scalar(select(distance).order_by(distance).limit(1))
        return float(result) if result is not None else None
