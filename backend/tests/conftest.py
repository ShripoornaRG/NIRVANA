"""
Pytest configuration and shared fixtures.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
import networkx as nx

from app.core.database import get_db
from app.core.road_graph import road_graph_store
from main import app


class FakeResult:
    def mappings(self):
        return self

    def all(self):
        return []

    def first(self):
        return None

    def scalars(self):
        return self


class FakeSession:
    def __init__(self):
        self.records = {}

    async def execute(self, _statement):
        return FakeResult()

    async def merge(self, record):
        self.records[(type(record), record.scenario_id)] = record
        return record

    async def commit(self):
        return None

    def add_all(self, records):
        self.added_records = records

    async def get(self, model, key):
        return self.records.get((model, key))


@pytest.fixture
def road_graph():
    graph = nx.MultiDiGraph()
    graph.add_node(1, x=77.5946, y=12.9716)
    graph.add_node(2, x=77.6100, y=12.9500)
    graph.add_node(3, x=77.6245, y=12.9352)
    graph.add_edge(1, 2, key=0, osmid=101, highway="primary", length=3000.0, travel_time=300.0)
    graph.add_edge(2, 3, key=0, osmid=102, highway="secondary", length=2500.0, travel_time=250.0)
    return graph


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture
async def client(road_graph):
    """Async HTTP test client for the FastAPI app."""
    fake_session = FakeSession()

    async def override_get_db():
        yield fake_session

    app.dependency_overrides[get_db] = override_get_db
    await road_graph_store.replace_graph(road_graph)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.pop(get_db, None)
    await road_graph_store.replace_graph(nx.MultiDiGraph())
