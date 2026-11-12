"""PostGIS-backed GeoJSON access for the interactive map."""

from __future__ import annotations

import json
import logging
import math
import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from shapely.geometry import box, shape

from app.core.road_graph import graph_edge_geometry, road_graph_store, segment_id_for
from app.models.models import (
    ElevationZone,
    Facility,
    FloodLocation,
    Intervention as InterventionModel,
    LandUse,
    RoadSegment,
    StormwaterDrain,
    SusceptibilityCell,
    WaterBody,
)
from app.schemas.map_layers import GeoJSONFeature, GeoJSONFeatureCollection, GeoJSONGeometry
from app.services.graph_data_service import enrich_graph

logger = logging.getLogger(__name__)

_LAYER_CACHE: dict[str, list[GeoJSONFeature]] = {}
_db_offline_until: float = 0.0

_LAYER_MODELS: dict[str, tuple[type[Any], tuple[str, ...]]] = {
    "flood_locations": (FloodLocation, ("source", "license", "description", "year_reported")),
    "roads": (
        RoadSegment,
        (
            "osm_id",
            "name",
            "road_class",
            "source",
            "license",
            "length_m",
            "travel_time_s",
            "flood_risk_score",
            "centrality_score",
            "composite_score",
        ),
    ),
    "stormwater_drains": (
        StormwaterDrain,
        ("drain_id", "drain_type", "source", "license"),
    ),
    "water_bodies": (WaterBody, ("name", "water_type", "source", "license")),
    "facilities": (
        Facility,
        ("name", "facility_type", "address", "osm_id", "source", "license"),
    ),
    "interventions": (
        InterventionModel,
        (
            "name",
            "description",
            "estimated_cost_inr",
            "expected_benefit",
            "target_segment_ids",
        ),
    ),
    "elevation_zones": (
        ElevationZone,
        ("elevation_class", "elevation_m", "source", "license"),
    ),
    "land_use": (LandUse, ("land_class", "source", "license")),
    "susceptibility": (SusceptibilityCell, ("risk_score", "risk_label")),
}


def parse_bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    """Parse API order lat_min,lon_min,lat_max,lon_max."""
    if bbox is None:
        return None
    try:
        values = tuple(float(part.strip()) for part in bbox.split(","))
    except ValueError as exc:
        raise ValueError("bbox must contain four numeric coordinates.") from exc
    if len(values) != 4 or not all(math.isfinite(value) for value in values):
        raise ValueError("bbox must contain four finite coordinates.")
    lat_min, lon_min, lat_max, lon_max = values
    if not (-90 <= lat_min < lat_max <= 90 and -180 <= lon_min < lon_max <= 180):
        raise ValueError("bbox coordinates are invalid or out of order.")
    return lat_min, lon_min, lat_max, lon_max


class MapService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_layer(
        self,
        layer_id: str,
        bbox: str | None = None,
    ) -> GeoJSONFeatureCollection:
        if layer_id not in _LAYER_MODELS:
            raise ValueError(f"Unknown map layer: {layer_id}")
        parsed_bbox = parse_bbox(bbox)

        if layer_id == "roads":
            graph = await road_graph_store.get_graph()
            if graph.number_of_edges() > 0:
                graph = await enrich_graph(graph, self.db)
                return self._graph_roads(graph, parsed_bbox)

        model, property_names = _LAYER_MODELS[layer_id]
        geometry = func.ST_AsGeoJSON(model.geom).label("geometry")
        columns = [getattr(model, name).label(name) for name in property_names]
        statement = select(geometry, *columns)
        if parsed_bbox is not None:
            lat_min, lon_min, lat_max, lon_max = parsed_bbox
            envelope = func.ST_MakeEnvelope(lon_min, lat_min, lon_max, lat_max, 4326)
            statement = statement.where(func.ST_Intersects(model.geom, envelope))
        if layer_id == "facilities":
            statement = statement.order_by(Facility.id)

        if getattr(self.db, "is_offline", False):
            return self._fallback_layer(layer_id, parsed_bbox)

        global _db_offline_until
        rows = []
        if time.time() >= _db_offline_until:
            try:
                rows = (await self.db.execute(statement)).mappings().all()
            except Exception as e:
                _db_offline_until = time.time() + 60.0
                logger.debug(f"Database query failed for layer '{layer_id}': {e}. Using reference data.")

        if not rows:
            return self._fallback_layer(layer_id, parsed_bbox)

        features = []
        for row in rows:
            geometry_json = row["geometry"]
            if geometry_json is None:
                continue
            if isinstance(geometry_json, str):
                geometry_json = json.loads(geometry_json)
            features.append(
                GeoJSONFeature(
                    geometry=GeoJSONGeometry(**geometry_json),
                    properties={name: row[name] for name in property_names},
                )
            )
        if parsed_bbox is None:
            _LAYER_CACHE[layer_id] = features
        return GeoJSONFeatureCollection(features=features, total_count=len(features))

    async def get_facilities(
        self,
        facility_type: str | None = None,
        bbox: str | None = None,
    ) -> GeoJSONFeatureCollection:
        parsed_bbox = parse_bbox(bbox)
        statement = select(
            func.ST_AsGeoJSON(Facility.geom).label("geometry"),
            Facility.name,
            Facility.facility_type,
            Facility.address,
            Facility.osm_id,
            Facility.source,
            Facility.license,
        )
        if facility_type:
            statement = statement.where(Facility.facility_type == facility_type)
        if parsed_bbox is not None:
            lat_min, lon_min, lat_max, lon_max = parsed_bbox
            statement = statement.where(
                func.ST_Intersects(
                    Facility.geom,
                    func.ST_MakeEnvelope(lon_min, lat_min, lon_max, lat_max, 4326),
                )
            )

        if getattr(self.db, "is_offline", False):
            return self._fallback_layer("facilities", parsed_bbox)

        rows = []
        try:
            rows = (await self.db.execute(statement.order_by(Facility.id))).mappings().all()
        except Exception:
            rows = []

        if not rows:
            return self._fallback_layer("facilities", parsed_bbox)

        features = []
        for row in rows:
            geometry_json = row["geometry"]
            if geometry_json is None:
                continue
            if isinstance(geometry_json, str):
                geometry_json = json.loads(geometry_json)
            features.append(
                GeoJSONFeature(
                    geometry=GeoJSONGeometry(**geometry_json),
                    properties={
                        "name": row["name"],
                        "facility_type": row["facility_type"],
                        "address": row["address"],
                        "osm_id": row["osm_id"],
                        "source": row["source"],
                        "license": row["license"],
                    },
                )
            )
        if bbox is None:
            _LAYER_CACHE["facilities"] = features
        return GeoJSONFeatureCollection(features=features, total_count=len(features))

    def _fallback_layer(
        self,
        layer_id: str,
        parsed_bbox: tuple[float, float, float, float] | None,
    ) -> GeoJSONFeatureCollection:
        """Serve validated reference layers & ML grid when DB is offline or empty."""
        if parsed_bbox is None and layer_id in _LAYER_CACHE:
            cached = _LAYER_CACHE[layer_id]
            return GeoJSONFeatureCollection(features=cached, total_count=len(cached))

        from app.services.ml_service import ml_service, DLAT, DLON
        from app.services.seed_service import (
            CANDIDATE_INTERVENTIONS,
            FLOOD_HOTSPOTS,
            HOSPITALS,
            LAKES,
            STORMWATER_DRAINS,
        )

        features: list[GeoJSONFeature] = []

        if layer_id == "susceptibility":
            geojson = ml_service.get_susceptibility_geojson(rain_mm=100.0, bbox=parsed_bbox)
            for f in geojson.get("features", []):
                features.append(
                    GeoJSONFeature(
                        geometry=GeoJSONGeometry(**f["geometry"]),
                        properties=f["properties"],
                    )
                )

        elif layer_id == "flood_locations":
            for name, lat, lon, severity in FLOOD_HOTSPOTS:
                if parsed_bbox:
                    lat_min, lon_min, lat_max, lon_max = parsed_bbox
                    if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
                        continue
                features.append(
                    GeoJSONFeature(
                        geometry=GeoJSONGeometry(type="Point", coordinates=[lon, lat]),
                        properties={
                            "name": name,
                            "source": "BBMP/KSNDMC Verified Hotspots",
                            "license": "OpenCity / Public Data",
                            "description": f"{name} (Vulnerability Severity: {severity})",
                            "year_reported": 2024,
                        },
                    )
                )

        elif layer_id == "facilities":
            for idx, (name, lat, lon, beds) in enumerate(HOSPITALS, start=1):
                if parsed_bbox:
                    lat_min, lon_min, lat_max, lon_max = parsed_bbox
                    if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
                        continue
                features.append(
                    GeoJSONFeature(
                        geometry=GeoJSONGeometry(type="Point", coordinates=[lon, lat]),
                        properties={
                            "name": f"{name} (~{beds} beds)",
                            "facility_type": "hospital",
                            "address": f"{name}, Bengaluru",
                            "osm_id": f"ref_hosp_{idx}",
                            "source": "BBMP Health Dept Reference",
                            "license": "Public Domain",
                        },
                    )
                )

        elif layer_id == "water_bodies":
            for name, lat, lon, area_ha in LAKES:
                if parsed_bbox:
                    lat_min, lon_min, lat_max, lon_max = parsed_bbox
                    if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
                        continue
                radius_m = math.sqrt((area_ha * 10000) / math.pi)
                r_lat = radius_m / 110570.0
                r_lon = radius_m / (111320.0 * math.cos(math.radians(lat)))
                poly_coords = [
                    [round(lon - r_lon, 6), round(lat - r_lat, 6)],
                    [round(lon + r_lon, 6), round(lat - r_lat, 6)],
                    [round(lon + r_lon, 6), round(lat + r_lat, 6)],
                    [round(lon - r_lon, 6), round(lat + r_lat, 6)],
                    [round(lon - r_lon, 6), round(lat - r_lat, 6)],
                ]
                features.append(
                    GeoJSONFeature(
                        geometry=GeoJSONGeometry(type="Polygon", coordinates=[poly_coords]),
                        properties={
                            "name": name,
                            "water_type": "lake",
                            "source": "BBMP Lake Inventory",
                            "license": "Public Domain",
                        },
                    )
                )

        elif layer_id == "stormwater_drains":
            for item in STORMWATER_DRAINS:
                coords = item["coordinates"]
                if parsed_bbox:
                    lat_min, lon_min, lat_max, lon_max = parsed_bbox
                    if not any(lat_min <= lat <= lat_max and lon_min <= lon <= lon_max for lon, lat in coords):
                        continue
                features.append(
                    GeoJSONFeature(
                        geometry=GeoJSONGeometry(
                            type="LineString",
                            coordinates=[[round(lon, 6), round(lat, 6)] for lon, lat in coords],
                        ),
                        properties={
                            "drain_id": item["drain_id"],
                            "drain_type": item["drain_type"],
                            "source": "BBMP SWD Master Plan",
                            "license": "Public Domain",
                        },
                    )
                )

        elif layer_id == "land_use":
            grid = ml_service.grid_df
            if not grid.empty:
                for _, row in grid.iterrows():
                    lat = float(row["lat"])
                    lon = float(row["lon"])
                    if parsed_bbox:
                        lat_min, lon_min, lat_max, lon_max = parsed_bbox
                        if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
                            continue
                    poly_coords = [
                        [round(lon - DLON, 6), round(lat - DLAT, 6)],
                        [round(lon + DLON, 6), round(lat - DLAT, 6)],
                        [round(lon + DLON, 6), round(lat + DLAT, 6)],
                        [round(lon - DLON, 6), round(lat + DLAT, 6)],
                        [round(lon - DLON, 6), round(lat - DLAT, 6)],
                    ]
                    features.append(
                        GeoJSONFeature(
                            geometry=GeoJSONGeometry(type="Polygon", coordinates=[poly_coords]),
                            properties={
                                "land_class": str(row.get("land_use", "Mixed")),
                                "source": "Bhuvan / LULC Baseline",
                                "license": "Open Data",
                            },
                        )
                    )

        elif layer_id == "elevation_zones":
            grid = ml_service.grid_df
            if not grid.empty:
                for _, row in grid.iterrows():
                    lat = float(row["lat"])
                    lon = float(row["lon"])
                    if parsed_bbox:
                        lat_min, lon_min, lat_max, lon_max = parsed_bbox
                        if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
                            continue
                    poly_coords = [
                        [round(lon - DLON, 6), round(lat - DLAT, 6)],
                        [round(lon + DLON, 6), round(lat - DLAT, 6)],
                        [round(lon + DLON, 6), round(lat + DLAT, 6)],
                        [round(lon - DLON, 6), round(lat + DLAT, 6)],
                        [round(lon - DLON, 6), round(lat - DLAT, 6)],
                    ]
                    elev = float(row.get("elevation_m", 900.0))
                    low = float(row.get("low_lying_m", 0.0))
                    features.append(
                        GeoJSONFeature(
                            geometry=GeoJSONGeometry(type="Polygon", coordinates=[poly_coords]),
                            properties={
                                "elevation_class": "low_lying" if low > 0 else "elevated",
                                "elevation_m": elev,
                                "source": "SRTM 30m / DEM Baseline",
                                "license": "Open Data",
                            },
                        )
                    )

        elif layer_id == "interventions":
            for item in CANDIDATE_INTERVENTIONS:
                lat = float(item["lat"])
                lon = float(item["lon"])
                if parsed_bbox:
                    lat_min, lon_min, lat_max, lon_max = parsed_bbox
                    if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
                        continue
                features.append(
                    GeoJSONFeature(
                        geometry=GeoJSONGeometry(type="Point", coordinates=[lon, lat]),
                        properties={
                            "name": item["name"],
                            "description": item["description"],
                            "estimated_cost_inr": item["cost_cr"] * 10_000_000.0,
                            "expected_benefit": item["benefit"],
                            "target_segment_ids": [],
                        },
                    )
                )

        if parsed_bbox is None:
            _LAYER_CACHE[layer_id] = features
        return GeoJSONFeatureCollection(features=features, total_count=len(features))

    @staticmethod
    def _graph_roads(graph: Any, bbox: tuple[float, float, float, float] | None) -> GeoJSONFeatureCollection:
        bounds = (
            box(bbox[1], bbox[0], bbox[3], bbox[2])
            if bbox is not None
            else None
        )
        features = []
        for u, v, key, data in graph.edges(keys=True, data=True):
            geometry = graph_edge_geometry(graph, u, v, data)
            if bounds is not None and not shape(geometry).intersects(bounds):
                continue
            raw_osm_id = data.get("osmid")
            properties = {
                "segment_id": segment_id_for(u, v, key, data),
                "osm_id": str(raw_osm_id) if raw_osm_id is not None else f"{u}-{v}-{key}",
                "name": data.get("name"),
                "road_class": data.get("highway"),
                "length_m": data.get("length"),
                "travel_time_s": data.get("travel_time"),
                "flood_risk_score": data.get("flood_risk_score"),
                "centrality_score": data.get("centrality_score"),
                "composite_score": data.get("composite_score"),
                "source": "OpenStreetMap",
                "license": "ODbL-1.0",
            }
            features.append(
                GeoJSONFeature(
                    geometry=GeoJSONGeometry(**geometry),
                    properties=properties,
                )
            )
        if bbox is None:
            _LAYER_CACHE["roads"] = features
        return GeoJSONFeatureCollection(features=features, total_count=len(features))
