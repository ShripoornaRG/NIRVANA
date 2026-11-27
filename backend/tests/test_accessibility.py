import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_accessibility_analysis_returns_valid_summary(client: AsyncClient):
    response = await client.post(
        "/api/v1/accessibility/analyze",
        json={"scenario": "normal", "facility_type": "hospital"},
    )
    assert response.status_code == 200
    data = response.json()
    summary = data["summary"]
    assert isinstance(summary["data_available"], bool)
    if summary["data_available"]:
        assert summary["facility_count"] > 0
        assert summary["pct_within_threshold"] is not None
    else:
        assert summary["pct_within_threshold"] is None


@pytest.mark.asyncio
async def test_unsupported_facility_type_is_rejected(client: AsyncClient):
    response = await client.post(
        "/api/v1/accessibility/analyze",
        json={"facility_type": "unknown"},
    )
    assert response.status_code == 422
