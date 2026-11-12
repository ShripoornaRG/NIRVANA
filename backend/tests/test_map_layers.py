"""
Tests for the /health and /api/v1/map endpoints.
"""

import pytest
from httpx import AsyncClient

from app.schemas.map_layers import GeoJSONFeature, GeoJSONGeometry
from app.services.map_data_service import MapDataService


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data


@pytest.mark.asyncio
async def test_list_layers(client: AsyncClient):
    response = await client.get("/api/v1/map/layers")
    assert response.status_code == 200
    data = response.json()
    assert "layers" in data
    assert len(data["layers"]) > 0


@pytest.mark.asyncio
async def test_get_flood_locations(client: AsyncClient):
    response = await client.get("/api/v1/map/flood-locations")
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"


@pytest.mark.asyncio
async def test_get_layer_flood_locations(client: AsyncClient):
    response = await client.get("/api/v1/map/layers/flood_locations")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_facilities(client: AsyncClient):
    response = await client.get("/api/v1/map/facilities")
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"


@pytest.mark.asyncio
async def test_roads_layer_uses_cached_graph(client: AsyncClient):
    response = await client.get("/api/v1/map/layers/roads")
    assert response.status_code == 200
    data = response.json()
    assert data["total_count"] == 2
    assert data["features"][0]["properties"]["source"] == "OpenStreetMap"


@pytest.mark.asyncio
async def test_invalid_bbox_is_rejected(client: AsyncClient):
    response = await client.get(
        "/api/v1/map/layers/flood_locations",
        params={"bbox": "13.0,77.5,12.9,77.6"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_import_requires_admin_key(client: AsyncClient):
    response = await client.post(
        "/api/v1/map/layers/flood_locations/import",
        json={
            "source": "test",
            "license": "CC-BY-4.0",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [77.6, 12.9]},
                    "properties": {},
                }
            ],
        },
    )
    assert response.status_code in (403, 503)


def test_polygon_map_import_geometry_is_normalized():
    feature = GeoJSONFeature(
        geometry=GeoJSONGeometry(
            type="Polygon",
            coordinates=[[[77.5, 12.9], [77.6, 12.9], [77.6, 13.0], [77.5, 12.9]]],
        ),
        properties={},
    )
    geometry = MapDataService._normalize_geometry(feature, "MultiPolygon", 0)
    assert geometry.geom_type == "MultiPolygon"


def test_map_import_rejects_coordinates_outside_lon_lat_ranges():
    feature = GeoJSONFeature(
        geometry=GeoJSONGeometry(type="Point", coordinates=[200, 12]),
        properties={},
    )
    with pytest.raises(ValueError, match="EPSG:4326"):
        MapDataService._normalize_geometry(feature, "Point", 0)
