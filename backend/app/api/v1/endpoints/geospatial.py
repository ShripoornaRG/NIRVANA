"""Spatial proximity and overlay analysis endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.geospatial import PointAnalysisRequest, PointAnalysisResponse
from app.services.geospatial_service import GeospatialService

router = APIRouter()


@router.post(
    "/point-analysis",
    response_model=PointAnalysisResponse,
    summary="Analyze nearby flood and infrastructure features",
)
async def analyze_point(
    body: PointAnalysisRequest,
    db: AsyncSession = Depends(get_db),
) -> PointAnalysisResponse:
    """Return nearby flood records, infrastructure distances, elevation, and land use."""
    return await GeospatialService(db).analyze_point(body)
