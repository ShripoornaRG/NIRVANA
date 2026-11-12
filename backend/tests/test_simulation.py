"""
Tests for the /api/v1/simulation endpoints.
"""

import pytest
from httpx import AsyncClient

from app.core.road_graph import segment_id_for


@pytest.mark.asyncio
async def test_list_scenarios(client: AsyncClient):
    response = await client.get("/api/v1/simulation/scenarios")
    assert response.status_code == 200
    data = response.json()
    assert len(data["scenarios"]) == 4


@pytest.mark.asyncio
async def test_run_simulation_predefined(client: AsyncClient):
    payload = {"scenario": "mild", "custom_disruptions": []}
    response = await client.post("/api/v1/simulation/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "scenario_id" in data
    assert "metrics" in data


@pytest.mark.asyncio
async def test_run_simulation_rainfall_scenario(client: AsyncClient):
    payload = {"scenario": "rain_100"}
    response = await client.post("/api/v1/simulation/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["scenario_id"] == "rain_100"
    assert "metrics" in data


@pytest.mark.asyncio
async def test_run_custom_simulation(client: AsyncClient, road_graph):
    graph = road_graph
    segment_id = segment_id_for(1, 2, 0, graph.edges[1, 2, 0])
    payload = {
        "scenario": "custom",
        "custom_disruptions": [
            {"segment_id": segment_id, "disruption_type": "full_closure"},
        ],
    }
    response = await client.post("/api/v1/simulation/run", json=payload)
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_compare_scenarios(client: AsyncClient):
    response = await client.get("/api/v1/simulation/compare")
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 4


@pytest.mark.asyncio
async def test_simulation_result_can_be_exported(client: AsyncClient):
    simulation = await client.post(
        "/api/v1/simulation/run",
        json={"scenario": "mild"},
    )
    assert simulation.status_code == 200
    exported = await client.get("/api/v1/reports/export/scenario/mild")
    assert exported.status_code == 200
    assert exported.json()["scenario_id"] == "mild"
