"""
Tests for the /api/v1/simulation endpoints.
"""

import pytest
from httpx import AsyncClient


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
async def test_run_custom_simulation(client: AsyncClient):
    payload = {
        "scenario": "custom",
        "custom_disruptions": [
            {"segment_id": 1, "disruption_type": "full_closure"},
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
