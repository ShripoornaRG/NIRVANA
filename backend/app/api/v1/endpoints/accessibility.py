"""
Accessibility endpoints  (Section 4.6 of README)
──────────────────────────────────────────────────
Evaluates how road disruptions affect access to hospitals, clinics,
fire stations, and other essential facilities.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.accessibility import (
    AccessibilityRequest,
    AccessibilityResult,
    AccessibilitySummary,
)
from app.services.accessibility_service import AccessibilityService

router = APIRouter()

ScenarioID = Literal["normal", "mild", "moderate", "severe"]


@router.post(
    "/analyze",
    response_model=AccessibilityResult,
    summary="Analyze accessibility for a given scenario",
)
async def analyze_accessibility(
    body: AccessibilityRequest,
    db: AsyncSession = Depends(get_db),
) -> AccessibilityResult:
    """
    Calculate travel times from origin locations to essential facilities
    under the specified disruption scenario.

    Returns:
    - Per-origin travel time to nearest facility
    - Unreachable origins
    - Average travel-time increase vs. baseline
    - Percentage of origins within threshold
    """
    service = AccessibilityService(db)
    try:
        return await service.analyze(body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/summary",
    response_model=AccessibilitySummary,
    summary="Accessibility summary across all scenarios",
)
async def accessibility_summary(
    facility_type: str = Query(
        "hospital",
        description="Facility type to assess: hospital | fire_station | clinic",
    ),
    db: AsyncSession = Depends(get_db),
) -> AccessibilitySummary:
    """
    Return an aggregated accessibility summary for the given facility type
    across all four disruption scenarios.  Useful for the dashboard comparison view.
    """
    service = AccessibilityService(db)
    try:
        return await service.summary_across_scenarios(facility_type=facility_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
