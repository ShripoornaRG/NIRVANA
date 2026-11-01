"""
Optimization endpoints  (Section 4.8 of README)
─────────────────────────────────────────────────
Budget-constrained infrastructure intervention prioritization.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.optimization import (
    InterventionCatalogueResponse,
    OptimizationRequest,
    OptimizationResult,
)
from app.services.optimization_service import OptimizationService

router = APIRouter()


@router.get(
    "/interventions",
    response_model=InterventionCatalogueResponse,
    summary="List candidate infrastructure interventions",
)
async def list_interventions(
    db: AsyncSession = Depends(get_db),
) -> InterventionCatalogueResponse:
    """
    Return all candidate infrastructure interventions with their
    estimated costs and expected benefits.
    """
    service = OptimizationService(db)
    return await service.list_interventions()


@router.post(
    "/optimize",
    response_model=OptimizationResult,
    summary="Run budget-constrained optimization",
)
async def optimize(
    body: OptimizationRequest,
    db: AsyncSession = Depends(get_db),
) -> OptimizationResult:
    """
    Select the combination of interventions that maximises accessibility
    improvement within the specified budget.

    Supported algorithms: `greedy` | `ilp` (Integer Linear Programming).
    """
    service = OptimizationService(db)
    return await service.optimize(body)
