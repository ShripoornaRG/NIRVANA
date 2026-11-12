"""
Flood Susceptibility endpoints  (Section 4.3 of README)
─────────────────────────────────────────────────────────
Exposes the ML susceptibility model outputs:
  • Per-location risk scores with contributing factor breakdown
  • Susceptibility GeoJSON layer (grid cells with flood probability & depth)
  • ML model evaluation metrics (precision, recall, F1, ROC-AUC, PR-AUC)
  • What-if scenario analysis across rainfall and drainage interventions
"""

from __future__ import annotations

from typing import Annotated, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.susceptibility import (
    SusceptibilityLayer,
    ModelMetricsResponse,
    SusceptibilityScoreRequest,
    SusceptibilityScoreResponse,
    WhatIfScenarioRequest,
    WhatIfScenarioResponse,
    ZoneRiskSummary,
)
from app.services.susceptibility_service import SusceptibilityService

router = APIRouter()


@router.get(
    "/layer",
    response_model=SusceptibilityLayer,
    summary="GeoJSON susceptibility layer",
)
async def get_susceptibility_layer(
    rain_mm: Annotated[
        float,
        Query(description="Rainfall scenario in mm (e.g. 50, 100, 150, 200)"),
    ] = 100.0,
    bbox: Annotated[
        str | None,
        Query(description="Optional bounding box: lat_min,lon_min,lat_max,lon_max"),
    ] = None,
    db: AsyncSession = Depends(get_db),
) -> SusceptibilityLayer:
    """
    Return the flood-susceptibility layer as a GeoJSON FeatureCollection.
    Each feature represents a ~1 km² cell with polygon geometry and risk properties.
    """
    service = SusceptibilityService(db)
    return await service.get_layer(rain_mm=rain_mm, bbox=bbox)


@router.get(
    "/model-metrics",
    response_model=ModelMetricsResponse,
    summary="ML model evaluation metrics",
)
async def get_model_metrics(
    db: AsyncSession = Depends(get_db),
) -> ModelMetricsResponse:
    """
    Return evaluation metrics for the trained susceptibility model:
    precision, recall, F1, ROC-AUC, PR-AUC, and confusion matrix.
    """
    service = SusceptibilityService(db)
    return await service.get_model_metrics()


@router.post(
    "/score",
    response_model=SusceptibilityScoreResponse,
    summary="Predict susceptibility score for a custom location",
)
async def predict_score(
    body: SusceptibilityScoreRequest,
    db: AsyncSession = Depends(get_db),
) -> SusceptibilityScoreResponse:
    """
    Predict the flood-susceptibility score for a user-supplied location
    using the trained ML model. Supports what-if rainfall and intervention flags.
    """
    service = SusceptibilityService(db)
    return await service.predict(body)


@router.post(
    "/scenario",
    response_model=WhatIfScenarioResponse,
    summary="Run what-if scenario simulation across grid cells",
)
async def run_scenario(
    body: WhatIfScenarioRequest,
    db: AsyncSession = Depends(get_db),
) -> WhatIfScenarioResponse:
    """
    Evaluate city-wide flood risk under user-defined rainfall, drainage upgrade,
    desilting, and green cover interventions. Returns zone breakdowns and affected population.
    """
    service = SusceptibilityService(db)
    return await service.run_scenario(body)


@router.get(
    "/zones",
    response_model=list[ZoneRiskSummary],
    summary="Zone-wise flood vulnerability summary",
)
async def get_zones_summary(
    rain_mm: Annotated[
        float,
        Query(description="Rainfall scenario in mm (e.g. 50, 100, 150, 200)"),
    ] = 100.0,
    db: AsyncSession = Depends(get_db),
) -> list[ZoneRiskSummary]:
    """
    Return flood vulnerability ranking and statistics for all 8 Bengaluru zones.
    """
    service = SusceptibilityService(db)
    res = await service.run_scenario(WhatIfScenarioRequest(rain_24h_mm=rain_mm))
    return res.zone_summary


@router.post(
    "/seed",
    summary="Seed PostGIS with real reference data and ML grid",
)
async def seed_reference_data(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Seed PostGIS database with real Bengaluru flood hotspots, lakes,
    hospitals, candidate interventions, and the 881 ML susceptibility grid cells.
    """
    from app.services.seed_service import SeedService

    service = SeedService(db)
    counts = await service.seed_all()
    return {"status": "ok", "seeded": counts}
