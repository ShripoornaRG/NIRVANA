"""Validated, append-only GeoJSON imports for PostGIS map layers."""

from __future__ import annotations

import math
from typing import Any

from geoalchemy2.shape import from_shape
from shapely.geometry import MultiLineString, MultiPolygon, shape
from shapely.validation import explain_validity
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    ElevationZone,
    Facility,
    FloodLocation,
    LandUse,
    StormwaterDrain,
    WaterBody,
)
from app.schemas.map_layers import GeoJSONFeature, MapLayerImportRequest


_LAYER_CONFIG: dict[str, tuple[type[Any], str]] = {
    "flood_locations": (FloodLocation, "Point"),
    "stormwater_drains": (StormwaterDrain, "MultiLineString"),
    "water_bodies": (WaterBody, "MultiPolygon"),
    "facilities": (Facility, "Point"),
    "elevation_zones": (ElevationZone, "MultiPolygon"),
    "land_use": (LandUse, "MultiPolygon"),
}


class MapDataService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def import_layer(
        self, layer_id: str, request: MapLayerImportRequest
    ) -> int:
        config = _LAYER_CONFIG.get(layer_id)
        if config is None:
            raise ValueError(f"Layer '{layer_id}' does not support imports.")
        model, expected_type = config
        records = []
        for index, feature in enumerate(request.features):
            geometry = self._normalize_geometry(feature, expected_type, index)
            properties = feature.properties
            values: dict[str, Any] = {
                "geom": from_shape(geometry, srid=4326),
                "source": request.source.strip(),
                "license": request.license.strip(),
            }
            if model is FloodLocation:
                values.update(
                    description=properties.get("description"),
                    year_reported=self._optional_int(properties.get("year_reported"), index),
                )
            elif model is StormwaterDrain:
                values.update(
                    drain_id=self._optional_text(properties.get("drain_id")),
                    drain_type=self._optional_text(
                        properties.get("drain_type", properties.get("type"))
                    ),
                )
            elif model is WaterBody:
                values.update(
                    name=self._optional_text(properties.get("name")),
                    water_type=self._optional_text(
                        properties.get("water_type", properties.get("type"))
                    ),
                )
            elif model is Facility:
                name = self._required_text(properties.get("name"), "name", index)
                facility_type = self._required_text(
                    properties.get("facility_type", properties.get("type")),
                    "facility_type",
                    index,
                )
                values.update(
                    name=name,
                    facility_type=facility_type.lower(),
                    address=self._optional_text(properties.get("address")),
                    osm_id=self._optional_text(properties.get("osm_id")),
                )
            elif model is ElevationZone:
                values.update(
                    elevation_class=self._optional_text(
                        properties.get("elevation_class", properties.get("class"))
                    ),
                    elevation_m=self._optional_float(properties.get("elevation_m"), index),
                )
            elif model is LandUse:
                values["land_class"] = self._optional_text(
                    properties.get("land_class", properties.get("class"))
                )
            records.append(model(**values))

        self.db.add_all(records)
        await self.db.commit()
        return len(records)

    @staticmethod
    def _normalize_geometry(
        feature: GeoJSONFeature, expected_type: str, index: int
    ) -> Any:
        try:
            geometry = shape(
                {"type": feature.geometry.type, "coordinates": feature.geometry.coordinates}
            )
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"Feature {index} has invalid geometry.") from exc
        if geometry.is_empty:
            raise ValueError(f"Feature {index} has an empty geometry.")
        if not geometry.is_valid:
            raise ValueError(
                f"Feature {index} has invalid geometry: {explain_validity(geometry)}"
            )
        bounds = geometry.bounds
        if not all(math.isfinite(value) for value in bounds) or (
            bounds[0] < -180
            or bounds[1] < -90
            or bounds[2] > 180
            or bounds[3] > 90
        ):
            raise ValueError(f"Feature {index} coordinates must be longitude/latitude in EPSG:4326.")

        if expected_type == "MultiPolygon" and geometry.geom_type == "Polygon":
            geometry = MultiPolygon([geometry])
        elif expected_type == "MultiLineString" and geometry.geom_type == "LineString":
            geometry = MultiLineString([geometry])
        if geometry.geom_type != expected_type:
            raise ValueError(
                f"Feature {index} must be {expected_type}; got {geometry.geom_type}."
            )
        return geometry

    @staticmethod
    def _required_text(value: Any, name: str, index: int) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Feature {index} requires a non-empty '{name}' property.")
        return value.strip()

    @staticmethod
    def _optional_text(value: Any) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            value = str(value)
        return value.strip() or None

    @staticmethod
    def _optional_int(value: Any, index: int) -> int | None:
        if value is None:
            return None
        try:
            if isinstance(value, bool):
                raise ValueError
            if isinstance(value, float) and not value.is_integer():
                raise ValueError
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Feature {index} has a non-integer year_reported.") from exc

    @staticmethod
    def _optional_float(value: Any, index: int) -> float | None:
        if value is None:
            return None
        try:
            parsed = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Feature {index} has a non-numeric elevation_m.") from exc
        if not math.isfinite(parsed):
            raise ValueError(f"Feature {index} has a non-finite elevation_m.")
        return parsed
