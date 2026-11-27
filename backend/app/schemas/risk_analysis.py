"""
Pydantic schemas for P1 + P2 risk-analysis endpoints.

Covers:
  - Multi-day rainfall risk (P1)
  - Flood onset timing (P1)
  - Lake overflow risk (P2)
  - Drain priority list (P2)
  - Risk curve (P2)
  - Equity / vulnerability index (P2)
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# P1 – Multi-day rainfall risk
# ---------------------------------------------------------------------------


class MultiDayRainRequest(BaseModel):
    """Request body for multi-day cumulative rainfall risk assessment."""

    daily_rain_mm: list[float] = Field(
        ...,
        min_length=2,
        max_length=7,
        description="Daily rainfall totals in mm (2–7 values, each 0–500 mm).",
        examples=[[20.0, 35.0, 110.0]],
    )
    zone: str | None = Field(
        default=None,
        description="Optional zone filter (e.g. 'East', 'South'). Omit for city-wide.",
    )


class MultiDayCellRisk(BaseModel):
    """Per-cell risk output for a multi-day rainfall scenario."""

    cell_id: str
    lat: float
    lon: float
    zone: str
    flood_probability: float
    flood_predicted: int
    severity_class: int
    risk_label: str
    antecedent_load: float = Field(
        description="Sum of all rainfall days except the last (antecedent soil moisture proxy)."
    )


class MultiDayRiskResponse(BaseModel):
    """City-wide or zone-level risk summary for a multi-day rainfall sequence."""

    days: int
    total_rain_mm: float
    antecedent_3day_mm: float
    forecast_rain_mm: float
    cells_at_risk: int
    total_cells: int
    people_at_risk: float
    zone_summary: list[dict[str, Any]]
    high_risk_cells: list[MultiDayCellRisk] = Field(
        description="Top 20 cells sorted by flood_probability descending."
    )


# ---------------------------------------------------------------------------
# P1 – Flood onset timing
# ---------------------------------------------------------------------------


class FloodOnsetRequest(BaseModel):
    """Request body for flood onset timing analysis."""

    rain_24h_mm: float = Field(
        default=100.0,
        ge=0,
        le=500,
        description="Total 24-hour rainfall in mm.",
    )
    peak_fraction: float = Field(
        default=0.4,
        ge=0.0,
        le=1.0,
        description="Fraction of daily rain falling in the peak hour.",
    )
    zone: str | None = Field(
        default=None,
        description="Optional zone filter.",
    )


class CellOnsetTiming(BaseModel):
    """Flood onset timing for a single grid cell."""

    cell_id: str
    lat: float
    lon: float
    zone: str
    threshold_rain_mm: float
    hours_to_onset: float
    onset_risk_label: str
    drain_capacity_mm_hr: float
    excess_mm_hr: float = Field(
        description="Effective runoff rate minus effective drain capacity (mm/hr)."
    )


class OnsetTimingResponse(BaseModel):
    """City-wide flood onset timing summary."""

    rain_24h_mm: float
    critical_cells: int
    mean_hours_to_onset: float
    cells: list[CellOnsetTiming]


# ---------------------------------------------------------------------------
# P2 – Lake overflow risk
# ---------------------------------------------------------------------------


class LakeOverflowRequest(BaseModel):
    """Request body for lake overflow risk assessment."""

    rain_mm: float = Field(
        default=150.0,
        ge=0,
        le=500,
        description="Scenario rainfall in mm.",
    )


class LakeRisk(BaseModel):
    """Overflow risk summary for a single lake (or lake cluster)."""

    lake_name: str | None
    lat: float
    lon: float
    lake_area_ha: float
    overflow_index: float
    affected_cells: int
    affected_people: float
    risk_label: str


class LakeOverflowResponse(BaseModel):
    """City-wide lake overflow risk response."""

    rain_mm: float
    lakes_at_risk: int
    total_affected_cells: int
    total_people_at_risk: float
    lake_risks: list[LakeRisk]


# ---------------------------------------------------------------------------
# P2 – Drain priority list
# ---------------------------------------------------------------------------


class DrainPriorityItem(BaseModel):
    """Single drain segment with maintenance priority scoring."""

    rank: int
    segment_id: str
    drain_id: str
    drain_type: str
    zone: str | None
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    priority_score: float
    silt_fraction: float
    encroached: int
    choke_point: int
    capacity_m3s: float
    design_capacity_m3s: float
    capacity_deficit_pct: float
    action_recommended: str


class DrainPriorityResponse(BaseModel):
    """Prioritised drain maintenance list."""

    total_segments_assessed: int
    critical_count: int
    high_count: int
    medium_count: int
    segments: list[DrainPriorityItem]


# ---------------------------------------------------------------------------
# P2 – Risk curve
# ---------------------------------------------------------------------------


class RiskCurvePoint(BaseModel):
    """City-wide or zone-level flooding statistics at one rainfall level."""

    rain_mm: float
    cells_flooded: int
    pct_flooded: float
    people_at_risk: float


class ZoneRiskCurve(BaseModel):
    """Risk curve for a single administrative zone."""

    zone: str
    points: list[RiskCurvePoint]


class RiskCurveResponse(BaseModel):
    """Full risk curve across a range of rainfall intensities."""

    rain_values_mm: list[float]
    city_curve: list[RiskCurvePoint]
    zone_curves: list[ZoneRiskCurve]


# ---------------------------------------------------------------------------
# P2 – Equity / vulnerability index
# ---------------------------------------------------------------------------


class VulnerabilityCell(BaseModel):
    """Composite vulnerability score for a single grid cell."""

    cell_id: str
    lat: float
    lon: float
    zone: str
    flood_probability: float
    pop_density_per_km2: float
    dist_hospital_km: float
    vulnerability_index: float
    flood_rank: int = Field(description="Rank by flood probability (1 = highest risk).")
    access_rank: int = Field(description="Rank by hospital distance (1 = farthest).")
    pop_rank: int = Field(description="Rank by population density (1 = densest).")
    vulnerability_label: str


class EquityResponse(BaseModel):
    """City-wide equity and vulnerability index response."""

    total_cells: int
    highly_vulnerable_cells: int
    zones_ranked: list[dict[str, Any]]
    top_vulnerable_cells: list[VulnerabilityCell]


# ---------------------------------------------------------------------------
# Historical flood return period
# ---------------------------------------------------------------------------


class ReturnPeriodCell(BaseModel):
    """Estimated flood return period and annualised flood risk for a cell."""

    cell_id: str
    lat: float
    lon: float
    zone: str
    hist_flood_count_2015_24: int
    threshold_rain_mm: float
    annual_exceedance_prob: float = Field(
        description="Estimated annual probability (0–1) of exceeding flood threshold"
    )
    expected_flood_days_per_year: float
    return_period_years: float = Field(
        description="Expected years between flood events (1 / annual_exceedance_prob)"
    )
    return_period_band: str = Field(
        description="Annual (≤2 yr) | Frequent (2–5 yr) | Moderate (5–15 yr) | Rare (15–30 yr) | Very Rare (>30 yr)"
    )


class ReturnPeriodResponse(BaseModel):
    """City-wide or zone-level flood return period summary."""

    total_cells: int
    annual_flood_cells: int = Field(description="Cells with return_period_years ≤ 2.0")
    frequent_flood_cells: int = Field(description="Cells with 2.0 < return_period_years ≤ 5.0")
    median_return_period_years: float
    zone_summary: list[dict[str, Any]]
    cells: list[ReturnPeriodCell]
