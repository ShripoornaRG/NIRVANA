"""
Pydantic schemas for Flood Threshold & Capacity Analysis API.

Covers:
  - CellThreshold          : per-cell minimum rainfall threshold that triggers flood prediction
  - ThresholdLayerResponse : GeoJSON FeatureCollection of threshold data with city-wide stats
  - CapacityScoreResult    : per-cell composite drainage + soil absorption capacity score
  - CapacityLayerResponse  : GeoJSON FeatureCollection of capacity scores with stats
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Threshold schemas
# ---------------------------------------------------------------------------


class CellThreshold(BaseModel):
    """Per-cell flood threshold result.

    ``threshold_rain_mm`` is the minimum 24-hour rainfall (mm) at which the
    trained model predicts a flood for this cell.  Cells that never flood even
    at 300 mm get threshold = 300.
    """

    cell_id: str = Field(description="Unique grid cell identifier")
    lat: float = Field(description="Cell centroid latitude (°N)")
    lon: float = Field(description="Cell centroid longitude (°E)")
    zone: str = Field(description="Administrative zone name")
    threshold_rain_mm: float = Field(
        description="Minimum 24 h rainfall (mm) causing predicted flood"
    )
    safety_margin_mm: float = Field(
        description=(
            "Threshold minus city-wide 90th-percentile monsoon rainfall (~120 mm). "
            "Negative values indicate the cell floods below the typical heavy-rain day."
        )
    )
    vulnerability_band: str = Field(
        description=(
            "Vulnerability classification: "
            "'Critical' (<60 mm), 'High' (<100 mm), 'Medium' (<150 mm), "
            "'Low' (<200 mm), 'Very Low' (≥200 mm)"
        )
    )
    effective_capacity_mm_hr: float = Field(
        description="Drain capacity de-rated for silt: drain_capacity_mm_hr × (1 − 0.45 × silt_index)"
    )
    drain_capacity_mm_hr: float = Field(
        description="Raw hydraulic drainage capacity of the cell (mm/hr)"
    )
    drain_silt_index: float = Field(
        description="Area-weighted average silt fraction of drains within this cell (0–0.75)"
    )


class ThresholdLayerResponse(BaseModel):
    """GeoJSON FeatureCollection of per-cell flood thresholds plus city-wide stats."""

    type: str = Field(default="FeatureCollection")
    features: list[dict[str, Any]] = Field(
        description="GeoJSON polygon Features, one per grid cell"
    )
    stats: dict[str, Any] = Field(
        description=(
            "City-wide summary: min_threshold_mm, max_threshold_mm, median_threshold_mm, "
            "total_cells, and per-band counts / percentages "
            "(pct_critical, pct_high, pct_medium, pct_low, pct_very_low, "
            "count_critical, count_high, count_medium, count_low, count_very_low)"
        )
    )


# ---------------------------------------------------------------------------
# Capacity schemas
# ---------------------------------------------------------------------------


class CapacityScoreResult(BaseModel):
    """Per-cell composite drainage-and-absorption capacity score.

    ``composite_capacity_mm`` summarises how much effective rainfall the cell
    can absorb / drain per hour before surface water accumulates.
    """

    cell_id: str = Field(description="Unique grid cell identifier")
    lat: float = Field(description="Cell centroid latitude (°N)")
    lon: float = Field(description="Cell centroid longitude (°E)")
    zone: str = Field(description="Administrative zone name")
    drain_capacity_mm_hr: float = Field(
        description="Raw hydraulic drainage capacity (mm/hr)"
    )
    effective_capacity_mm_hr: float = Field(
        description=(
            "Silt- and lining-adjusted drain capacity: "
            "drain_capacity_mm_hr × (1 − 0.45 × silt_index) × (1 + 0.2 × lined_frac)"
        )
    )
    soil_absorption_mm_hr: float = Field(
        description="Estimated soil infiltration rate: (1 − impervious_frac) × 18 mm/hr"
    )
    ponding_penalty: float = Field(
        description=(
            "Terrain-based penalty factor ∈ (0, 1]: "
            "1 / (1 + max(0, low_lying_m) × 0.08). "
            "Lower-lying cells retain surface water longer."
        )
    )
    composite_capacity_mm: float = Field(
        description=(
            "Final capacity metric: (effective_capacity_mm_hr + soil_absorption_mm_hr) × ponding_penalty. "
            "Higher = better able to handle intense rainfall."
        )
    )
    capacity_label: str = Field(
        description=(
            "Capacity classification: "
            "'Very Low' (<10), 'Low' (<20), 'Moderate' (<35), 'Good' (<55), 'High' (≥55)"
        )
    )


class CapacityLayerResponse(BaseModel):
    """GeoJSON FeatureCollection of per-cell capacity scores plus city-wide stats."""

    type: str = Field(default="FeatureCollection")
    features: list[dict[str, Any]] = Field(
        description="GeoJSON polygon Features, one per grid cell"
    )
    stats: dict[str, Any] = Field(
        description=(
            "City-wide summary: min_capacity, max_capacity, median_capacity, mean_capacity, "
            "total_cells, and per-label counts / percentages "
            "(count_very_low, count_low, count_moderate, count_good, count_high, "
            "pct_very_low, pct_low, pct_moderate, pct_good, pct_high)"
        )
    )
