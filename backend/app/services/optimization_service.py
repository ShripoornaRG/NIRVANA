"""
Optimization Service
─────────────────────
Budget-constrained infrastructure intervention selection using
Greedy or Integer Linear Programming (OR-Tools).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.optimization import (
    Intervention,
    InterventionCatalogueResponse,
    OptimizationRequest,
    OptimizationResult,
)

# Placeholder catalogue — replace with DB-backed data
_SAMPLE_INTERVENTIONS: list[Intervention] = [
    Intervention(
        id=1,
        name="Drain upgrade — Koramangala",
        description="Improve drainage capacity near high-risk road segments in Koramangala.",
        estimated_cost_inr=5_000_000,
        expected_benefit="Reduces flood_risk_score of 12 road segments by ~0.2",
        target_segment_ids=[101, 102, 103],
    ),
    Intervention(
        id=2,
        name="Alternative road — Bellandur link",
        description="Improve connectivity via secondary road near Bellandur lake.",
        estimated_cost_inr=8_000_000,
        expected_benefit="Provides alternative route for 4 critical segments",
        target_segment_ids=[201, 202],
    ),
    Intervention(
        id=3,
        name="Road elevation — HSR Layout",
        description="Raise road level at chronic flood points in HSR Layout.",
        estimated_cost_inr=12_000_000,
        expected_benefit="Removes 6 segments from high-risk category",
        target_segment_ids=[301, 302, 303, 304],
    ),
]


class OptimizationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_interventions(self) -> InterventionCatalogueResponse:
        """
        TODO: SELECT * FROM interventions ORDER BY estimated_cost_inr
        """
        return InterventionCatalogueResponse(interventions=_SAMPLE_INTERVENTIONS)

    async def optimize(self, request: OptimizationRequest) -> OptimizationResult:
        """
        TODO:
          Greedy: sort by benefit/cost ratio, select greedily until budget exhausted.
          ILP: use OR-Tools cp_model / knapsack_solver for optimal selection.
        """
        # Stub greedy — replace with real implementation
        selected: list[Intervention] = []
        remaining_budget = request.budget_inr
        for intervention in sorted(
            _SAMPLE_INTERVENTIONS,
            key=lambda i: i.estimated_cost_inr,
        ):
            if intervention.estimated_cost_inr <= remaining_budget:
                selected.append(intervention)
                remaining_budget -= intervention.estimated_cost_inr

        total_cost = request.budget_inr - remaining_budget
        return OptimizationResult(
            selected_interventions=selected,
            total_cost_inr=total_cost,
            expected_improvement={
                "note": "Improvement calculation not yet implemented.",
            },
            algorithm_used=request.algorithm,
            budget_utilization_pct=(total_cost / request.budget_inr) * 100 if request.budget_inr else 0,
        )
