"""Budget-constrained selection of documented intervention candidates."""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2.shape import from_shape
from shapely.geometry import Point

from app.models.models import Intervention as InterventionModel
from app.schemas.optimization import (
    Intervention,
    InterventionCatalogueResponse,
    InterventionCreate,
    OptimizationRequest,
    OptimizationResult,
)


class OptimizationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_interventions(self) -> InterventionCatalogueResponse:
        rows = []
        try:
            statement = select(InterventionModel).order_by(
                InterventionModel.estimated_cost_inr,
                InterventionModel.id,
            )
            rows = (await self.db.execute(statement)).scalars().all()
        except Exception:
            rows = []
        return InterventionCatalogueResponse(
            interventions=[self._to_schema(row) for row in rows]
        )

    async def create_intervention(
        self, request: InterventionCreate
    ) -> Intervention:
        record = InterventionModel(
            name=request.name,
            description=request.description,
            estimated_cost_inr=request.estimated_cost_inr,
            expected_benefit=request.expected_benefit,
            target_segment_ids=request.target_segment_ids,
            geom=(
                from_shape(Point(request.lon, request.lat), srid=4326)
                if request.lon is not None and request.lat is not None
                else None
            ),
        )
        self.db.add(record)
        await self.db.commit()
        await self.db.refresh(record)
        return self._to_schema(record)

    async def optimize(self, request: OptimizationRequest) -> OptimizationResult:
        catalogue = await self.list_interventions()
        candidates = [
            item
            for item in catalogue.interventions
            if item.estimated_cost_inr <= request.budget_inr
        ]
        values = self._segment_values(candidates)
        if request.algorithm == "ilp":
            selected = self._select_ilp(candidates, values, request.budget_inr)
        else:
            selected = self._select_greedy(candidates, values, request.budget_inr)

        candidate_segments = {
            segment_id
            for intervention in candidates
            for segment_id in intervention.target_segment_ids
        }
        selected_segments = {
            segment_id
            for intervention in selected
            for segment_id in intervention.target_segment_ids
        }
        total_cost = sum(item.estimated_cost_inr for item in selected)
        total_value = sum(values.get(segment_id, 1.0) for segment_id in selected_segments)
        return OptimizationResult(
            selected_interventions=selected,
            total_cost_inr=total_cost,
            expected_improvement={
                "requested_objective": request.objective,
                "optimized_proxy": "unique target road-segment coverage",
                "scenario": request.scenario,
                "target_segments_covered": len(selected_segments),
                "candidate_target_segments": len(candidate_segments),
                "target_segment_coverage_pct": (
                    len(selected_segments) / len(candidate_segments) * 100
                    if candidate_segments
                    else 0.0
                ),
                "relative_benefit_score": round(total_value, 3),
                "assumption": (
                    "Coverage of listed target road segments is a planning proxy only. "
                    "Hydraulic flood reduction and travel-time improvement are not "
                    "claimed without validated intervention-effect data."
                ),
            },
            algorithm_used=request.algorithm,
            budget_utilization_pct=total_cost / request.budget_inr * 100,
        )

    @staticmethod
    def _to_schema(row: Any) -> Intervention:
        return Intervention(
            id=row.id,
            name=row.name,
            description=row.description or "",
            estimated_cost_inr=row.estimated_cost_inr,
            expected_benefit=row.expected_benefit or "",
            target_segment_ids=list(row.target_segment_ids or []),
        )

    @staticmethod
    def _segment_values(candidates: list[Intervention]) -> dict[int, float]:
        # Until measured intervention effects are stored, each declared target
        # contributes one equal unit of transparent coverage benefit.
        return {
            segment_id: 1.0
            for intervention in candidates
            for segment_id in intervention.target_segment_ids
        }

    @staticmethod
    def _select_greedy(
        candidates: list[Intervention],
        values: dict[int, float],
        budget: float,
    ) -> list[Intervention]:
        remaining = budget
        covered: set[int] = set()
        selected = []
        pending = list(candidates)
        while pending:
            affordable = [item for item in pending if item.estimated_cost_inr <= remaining]
            if not affordable:
                break
            best = max(
                affordable,
                key=lambda item: (
                    sum(values.get(segment_id, 1.0) for segment_id in item.target_segment_ids if segment_id not in covered)
                    / item.estimated_cost_inr,
                    -item.estimated_cost_inr,
                    -item.id,
                ),
            )
            marginal = set(best.target_segment_ids) - covered
            if not marginal:
                pending.remove(best)
                continue
            selected.append(best)
            covered.update(marginal)
            remaining -= best.estimated_cost_inr
            pending.remove(best)
        return selected

    @staticmethod
    def _select_ilp(
        candidates: list[Intervention],
        values: dict[int, float],
        budget: float,
    ) -> list[Intervention]:
        if not candidates:
            return []
        from ortools.sat.python import cp_model

        segments = sorted(
            {
                segment_id
                for intervention in candidates
                for segment_id in intervention.target_segment_ids
            }
        )
        if not segments:
            return []
        model = cp_model.CpModel()
        selected_vars = [model.NewBoolVar(f"intervention_{item.id}") for item in candidates]
        segment_vars = {segment_id: model.NewBoolVar(f"segment_{segment_id}") for segment_id in segments}
        model.Add(
            sum(math.ceil(item.estimated_cost_inr * 100) * selected_vars[index]
                for index, item in enumerate(candidates))
            <= math.floor(budget * 100)
        )
        for segment_id, covered_var in segment_vars.items():
            covering = [
                selected_vars[index]
                for index, item in enumerate(candidates)
                if segment_id in item.target_segment_ids
            ]
            model.Add(covered_var <= sum(covering))
            for selected_var in covering:
                model.Add(covered_var >= selected_var)
        model.Maximize(
            sum(
                int(round(values.get(segment_id, 1.0) * 1000)) * variable
                for segment_id, variable in segment_vars.items()
            )
        )
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 10.0
        solver.parameters.num_search_workers = 1
        status = solver.Solve(model)
        if status == cp_model.INFEASIBLE:
            return []
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            raise RuntimeError(
                f"OR-Tools could not solve the intervention model (status={solver.StatusName(status)})."
            )
        return [
            item
            for index, item in enumerate(candidates)
            if solver.Value(selected_vars[index])
        ]
