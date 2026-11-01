"""
Reports & Export endpoints  (Section 4.10 of README)
──────────────────────────────────────────────────────
Allows users to export data and generate summaries.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.reports_service import ReportsService

router = APIRouter()


@router.get(
    "/export/flood-locations",
    summary="Export flood locations as GeoJSON",
)
async def export_flood_locations(
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Download the flood-prone location dataset as a GeoJSON file."""
    service = ReportsService(db)
    return await service.export_geojson("flood_locations")


@router.get(
    "/export/road-risk-scores",
    summary="Export road risk scores as CSV",
)
async def export_road_risk_scores(
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Download road-segment risk scores as a CSV file."""
    service = ReportsService(db)
    return await service.export_csv("road_risk_scores")


@router.get(
    "/export/scenario/{scenario_id}",
    summary="Export scenario results as JSON",
)
async def export_scenario(
    scenario_id: str,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Download the results of a previously run simulation scenario as JSON."""
    service = ReportsService(db)
    return await service.export_scenario(scenario_id)
