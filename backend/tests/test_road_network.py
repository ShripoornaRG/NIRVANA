"""
Tests for the /api/v1/network endpoints.
"""

import pytest
import networkx as nx
from httpx import AsyncClient

from app.core.road_graph import select_scenario_edges
from app.services.road_network_service import RoadNetworkService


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


@pytest.mark.asyncio
async def test_route_calculation_rainfall_scenario(client: AsyncClient):
    payload = {
        "origin": {"lat": 12.9716, "lon": 77.5946},
        "destination": {"lat": 12.9352, "lon": 77.6245},
        "weight": "travel_time",
        "scenario": "rain_100",
    }
    response = await client.post("/api/v1/network/route", json=payload)
    assert response.status_code in (200, 404)


def test_scenario_disrupts_highest_risk_fraction():
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2, key=0, osmid=10, flood_risk_score=0.2)
    graph.add_edge(2, 3, key=0, osmid=11, flood_risk_score=0.9)
    selected = select_scenario_edges(graph, "mild")
    assert len(selected) == 1
    assert selected[0][3]["flood_risk_score"] == 0.9


@pytest.mark.asyncio
async def test_graph_segments_are_upserted_with_stable_ids(road_graph):
    class Session:
        def __init__(self):
            self.statements = []
            self.committed = False

        async def execute(self, statement):
            self.statements.append(statement)

        async def commit(self):
            self.committed = True

    session = Session()
    await RoadNetworkService(session)._persist_graph_segments(road_graph)
    assert len(session.statements) == 2
    assert session.committed is True
