"""
Accessibility Service
──────────────────────
Calculates travel time from origin locations to essential facilities
under different disruption scenarios.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.accessibility import (
    AccessibilityRequest,
    AccessibilityResult,
    AccessibilitySummary,
    ScenarioAccessibilitySummary,
)


class AccessibilityService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def analyze(self, request: AccessibilityRequest) -> AccessibilityResult:
        """
        TODO:
          1. Load origin points (residential grid or ward centroids).
          2. Load facility locations filtered by request.facility_type.
          3. Apply disruption scenario to graph.
          4. For each origin, run shortest-path to nearest facility.
          5. Build per-origin AccessibilityResult.
        """
        return AccessibilityResult(
            scenario=request.scenario,
            facility_type=request.facility_type,
            origins=[],
            summary={
                "avg_travel_time_s": 0.0,
                "unreachable_count": 0,
                "pct_within_threshold": 100.0,
            },
        )

    async def summary_across_scenarios(
        self, facility_type: str = "hospital"
    ) -> AccessibilitySummary:
        """
        TODO: call self.analyze() for each scenario and aggregate.
        """
        return AccessibilitySummary(
            facility_type=facility_type,
            scenarios=[
                ScenarioAccessibilitySummary(
                    scenario=s,
                    avg_travel_time_s=0.0,
                    unreachable_count=0,
                    pct_within_threshold=100.0,
                    hospital_count_accessible=0,
                )
                for s in ["normal", "mild", "moderate", "severe"]
            ],
        )
