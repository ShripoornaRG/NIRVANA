"""
Tests for the /health and /api/v1/map endpoints.
"""

import pytest
from httpx import AsyncClient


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
