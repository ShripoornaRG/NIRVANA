import pytest
from httpx import AsyncClient

from app.schemas.optimization import Intervention
from app.services.optimization_service import OptimizationService


@pytest.mark.asyncio
async def test_optimizer_respects_budget_and_counts_unique_target_segments():
    candidates = [
        Intervention(
            id=1,
            name="A",
            description="",
            estimated_cost_inr=5,
            expected_benefit="",
            target_segment_ids=[1, 2],
        ),
        Intervention(
            id=2,
            name="B",
            description="",
            estimated_cost_inr=4,
            expected_benefit="",
            target_segment_ids=[2, 3],
        ),
        Intervention(
            id=3,
            name="C",
            description="",
            estimated_cost_inr=6,
            expected_benefit="",
            target_segment_ids=[4],
        ),
    ]
    selected = OptimizationService._select_ilp(
        candidates,
        {1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0},
        budget=9,
    )
    assert {item.id for item in selected} == {1, 2}
    assert sum(item.estimated_cost_inr for item in selected) <= 9


@pytest.mark.asyncio
async def test_optimization_endpoint_returns_empty_catalogue_clearly(client: AsyncClient):
    response = await client.post(
        "/api/v1/optimization/optimize",
        json={"budget_inr": 1_000_000, "algorithm": "greedy"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["selected_interventions"] == []
    assert data["expected_improvement"]["optimized_proxy"] == "unique target road-segment coverage"
