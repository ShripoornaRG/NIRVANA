import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_point_analysis_rejects_out_of_range_coordinates(client: AsyncClient):
    response = await client.post(
        "/api/v1/geospatial/point-analysis",
        json={"lat": 12.9, "lon": 200, "radius_m": 500},
    )
    assert response.status_code == 422
