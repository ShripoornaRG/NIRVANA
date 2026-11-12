"""PostGIS-backed GeoJSON access for the interactive map."""

from __future__ import annotations

import json
import math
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
        rows = (await self.db.execute(statement)).mappings().all()

        if layer_id == "susceptibility" and not rows:
            from app.services.ml_service import ml_service
            geojson = ml_service.get_susceptibility_geojson(rain_mm=100.0, bbox=parsed_bbox)
            features = [
                GeoJSONFeature(
                    geometry=GeoJSONGeometry(**f["geometry"]),
                    properties=f["properties"],
                )
                for f in geojson.get("features", [])
            ]
            return GeoJSONFeatureCollection(features=features, total_count=len(features))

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
        rows = (await self.db.execute(statement.order_by(Facility.id))).mappings().all()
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
        return GeoJSONFeatureCollection(features=features, total_count=len(features))
