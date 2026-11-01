"""
Flood Susceptibility endpoints  (Section 4.3 of README)
─────────────────────────────────────────────────────────
Exposes the ML susceptibility model outputs:
  • Per-location risk scores
  • Susceptibility raster/layer
  • Model performance metrics
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.susceptibility import (
    SusceptibilityLayer,
    ModelMetricsResponse,
    SusceptibilityScoreRequest,
    SusceptibilityScoreResponse,
)
from app.services.susceptibility_service import SusceptibilityService

router = APIRouter()


@router.get(
    "/layer",
    response_model=SusceptibilityLayer,
    summary="GeoJSON susceptibility layer",
)
async def get_susceptibility_layer(
    db: AsyncSession = Depends(get_db),
) -> SusceptibilityLayer:
    """
    Return the flood-susceptibility layer as a GeoJSON FeatureCollection.
    Each feature has a `risk_score` property in [0, 1].
    """
    service = SusceptibilityService(db)
    return await service.get_layer()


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
    precision, recall, F1, ROC-AUC, and confusion matrix.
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
    using the trained ML model.
    """
    service = SusceptibilityService(db)
    return await service.predict(body)
