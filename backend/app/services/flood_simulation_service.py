"""
Flood Simulation Service
────────────────────────
Runs road-disruption simulations on the NetworkX road graph.

Implementation notes
────────────────────
• Predefined scenarios select road segments by flood_risk_score threshold.
• Custom scenarios accept explicit segment IDs.
• Full closure: remove edge from the working graph copy.
• Travel-time penalty: multiply travel_time edge attribute.
• After applying disruptions, recalculate connectivity and route metrics.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.flood_simulation import (
    SimulationRequest,
    SimulationResult,
    SimulationMetrics,
)

# Disruption fraction thresholds per predefined scenario
SCENARIO_RISK_THRESHOLDS: dict[str, float] = {
    "normal": 1.1,    # nothing disrupted
    "mild": 0.75,
    "moderate": 0.55,
    "severe": 0.35,
}


class FloodSimulationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def run_simulation(self, request: SimulationRequest) -> SimulationResult | None:
        """
        Execute a disruption simulation.

        TODO:
          1. Load road graph from cache.
          2. Determine which segments to disrupt:
             - Predefined scenario → segments with flood_risk_score >= threshold
             - Custom → use request.custom_disruptions
          3. Apply disruptions to a graph copy.
          4. Recalculate connected components → disconnected_nodes.
          5. Re-run shortest paths for sample origin-destination pairs.
          6. Compute metric deltas vs. normal scenario.
          7. Return SimulationResult.
        """
        # Stub — return empty result
        return SimulationResult(
            scenario_id=request.scenario,
            metrics=SimulationMetrics(
                total_disrupted_segments=0,
                disconnected_nodes=0,
                average_travel_time_increase_s=0.0,
                average_distance_increase_m=0.0,
                hospital_accessibility_pct=100.0,
                unreachable_origins=0,
            ),
            disrupted_segments=[],
            alternative_routes=[],
            comparison_vs_normal={},
        )

    async def compare_predefined_scenarios(self) -> list[SimulationResult]:
        """Run all four predefined scenarios and return results."""
        from app.schemas.flood_simulation import SimulationRequest as SR

        results = []
        for scenario_id in ["normal", "mild", "moderate", "severe"]:
            req = SR(scenario=scenario_id)  # type: ignore[arg-type]
            result = await self.run_simulation(req)
            if result:
                results.append(result)
        return results
