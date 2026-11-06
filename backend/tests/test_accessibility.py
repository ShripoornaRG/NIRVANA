import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_missing_facility_data_is_reported_as_unavailable(client: AsyncClient):
    response = await client.post(
        "/api/v1/accessibility/analyze",
        json={"scenario": "normal", "facility_type": "hospital"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["summary"]["data_available"] is False
    assert data["summary"]["pct_within_threshold"] is None


@pytest.mark.asyncio
async def test_unsupported_facility_type_is_rejected(client: AsyncClient):
    response = await client.post(
        "/api/v1/accessibility/analyze",
        json={"facility_type": "unknown"},
    )
    assert response.status_code == 422
