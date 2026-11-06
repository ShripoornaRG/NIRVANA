"""
Flood Simulation endpoints  (Section 4.5 of README)
─────────────────────────────────────────────────────
Allows the frontend to:
  • Define disruption scenarios (mild / moderate / severe / custom)
  • Run road-closure simulations
  • Compare before/after metrics
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.flood_simulation import (
    ScenarioListResponse,
    SimulationRequest,
    SimulationResult,
)
from app.services.flood_simulation_service import FloodSimulationService

router = APIRouter()


# ---------------------------------------------------------------------------
# Predefined scenario catalogue
# ---------------------------------------------------------------------------


@router.get(
    "/scenarios",
    response_model=ScenarioListResponse,
    summary="List available disruption scenarios",
)
async def list_scenarios() -> ScenarioListResponse:
    """
    Return the predefined disruption scenario catalogue.

    | Scenario | Description |
    |---|---|
    | normal | All roads available (baseline) |
    | mild | A limited number of vulnerable segments disrupted |
    | moderate | Multiple segments disrupted, substantial detours |
    | severe | Several important connections unavailable |
    """
    return ScenarioListResponse(
        scenarios=[
            {
                "id": "normal",
                "label": "Normal Conditions",
                "description": "All roads available — baseline configuration.",
                "disruption_fraction": 0.0,
            },
            {
                "id": "mild",
                "label": "Mild Disruption",
                "description": "A limited number of high-risk road segments are disrupted.",
                "disruption_fraction": 0.1,
            },
            {
                "id": "moderate",
                "label": "Moderate Disruption",
                "description": "Multiple vulnerable segments disrupted; substantial detours expected.",
                "disruption_fraction": 0.25,
            },
            {
                "id": "severe",
                "label": "Severe Disruption",
                "description": "Several important connections unavailable; possible disconnected zones.",
                "disruption_fraction": 0.50,
            },
        ]
    )


# ---------------------------------------------------------------------------
# Run simulation
# ---------------------------------------------------------------------------


@router.post(
    "/run",
    response_model=SimulationResult,
    summary="Run a flood-disruption simulation",
)
async def run_simulation(
    body: SimulationRequest,
    db: AsyncSession = Depends(get_db),
) -> SimulationResult:
    """
    Execute a road-disruption simulation and return:
    - Affected road segments (with geometry)
    - Connectivity changes (number of disconnected nodes)
    - Average additional travel distance / time
    - Alternative route suggestions
    - Comparison metrics vs. normal conditions
    """
    service = FloodSimulationService(db)
    try:
        result = await service.run_simulation(body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=422, detail="Simulation could not be executed with the given parameters.")
    return result


# ---------------------------------------------------------------------------
# Scenario comparison
# ---------------------------------------------------------------------------


@router.get(
    "/compare",
    response_model=list[SimulationResult],
    summary="Compare all four predefined disruption scenarios",
)
async def compare_scenarios(
    db: AsyncSession = Depends(get_db),
) -> list[SimulationResult]:
    """
    Run all four predefined scenarios and return their results side-by-side.
    Useful for populating the scenario-comparison dashboard.
    """
    service = FloodSimulationService(db)
    return await service.compare_predefined_scenarios()
