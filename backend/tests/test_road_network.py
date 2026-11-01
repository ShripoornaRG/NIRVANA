"""
Tests for the /api/v1/network endpoints.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_graph_summary(client: AsyncClient):
    response = await client.get("/api/v1/network/summary")
    assert response.status_code == 200
    data = response.json()
    assert "node_count" in data
    assert "edge_count" in data


@pytest.mark.asyncio
async def test_list_road_segments(client: AsyncClient):
    response = await client.get("/api/v1/network/segments")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_critical_roads(client: AsyncClient):
    response = await client.get("/api/v1/network/critical-roads?top_n=5")
    assert response.status_code == 200
    data = response.json()
    assert "roads" in data


@pytest.mark.asyncio
async def test_route_calculation(client: AsyncClient):
    payload = {
        "origin": {"lat": 12.9716, "lon": 77.5946},
        "destination": {"lat": 12.9352, "lon": 77.6245},
        "weight": "travel_time",
        "scenario": "normal",
    }
    response = await client.post("/api/v1/network/route", json=payload)
    # 404 is acceptable when graph is not yet loaded; 422 is not
    assert response.status_code in (200, 404)
