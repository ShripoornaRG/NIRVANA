"""
Pydantic schemas for Drainage Network API.

Covers:
  - Drain segments (SWD network at ~250 m resolution)
  - Per-cell drainage feature aggregates
  - Drainage health / risk summary
  - Intervention scenario (capacity upgrade, desilting, choke-point fix, encroachment clearing)
  - Drainage GeoJSON layer for the map
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Drain segment (one ~250 m stretch of a drain)
# ---------------------------------------------------------------------------

class DrainSegment(BaseModel):
    segment_id: str
    drain_id: str
    drain_type: str = Field(description="primary | secondary | tertiary")
    seq: int
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    length_km: float
    width_m: float
    depth_m: float
    lined: int = Field(description="1 = lined, 0 = unlined")
    manning_n: float
    bed_slope: float
    silt_fraction: float = Field(description="0 (clean) to 0.75 (heavily silted)")
    years_since_desilting: float
    encroached: int = Field(description="1 = encroached, 0 = clear")
    culverts: int
    choke_point: int = Field(description="1 = culvert choke-point present, 0 = clear")
    capacity_m3s: float = Field(description="Current carrying capacity (m³/s)")
    design_capacity_m3s: float = Field(description="Design (clean, un-silted) capacity (m³/s)")
    source: str


class DrainSegmentListResponse(BaseModel):
    total: int
    segments: list[DrainSegment]


# ---------------------------------------------------------------------------
# Per-cell drainage feature aggregates
# ---------------------------------------------------------------------------

class CellDrainageFeatures(BaseModel):
    cell_id: str
    drain_len_primary_km: float = Field(0.0, description="Total primary drain length within cell (km)")
    drain_len_secondary_km: float = Field(0.0, description="Total secondary drain length within cell (km)")
    drain_len_tertiary_km: float = Field(0.0, description="Total tertiary drain length within cell (km)")
    drain_density_km_per_km2: float = Field(0.0, description="Total drain length per km² of cell area")
    drain_capacity_mm_hr: float = Field(6.0, description="Effective local drainage capacity (mm/hr)")
    drain_silt_index: float = Field(0.5, description="Area-weighted average silt fraction (0–0.75)")
    drain_lined_frac: float = Field(0.0, description="Fraction of drain length that is lined")
    drain_encroached_frac: float = Field(0.0, description="Fraction of drain length with encroachments")
    years_since_desilting: float = Field(4.0, description="Area-weighted mean years since last desilting")
    culvert_choke_points: int = Field(0, description="Total number of culvert choke-points in cell")
    primary_load_index: float = Field(0.0, description="Upstream hydraulic load index on primary drains")
    dist_primary_drain_km: float = Field(5.0, description="Distance from cell centre to nearest primary drain (km)")
    dist_any_drain_km: float = Field(1.0, description="Distance from cell centre to nearest drain of any type (km)")


class CellDrainageListResponse(BaseModel):
    total: int
    cells: list[CellDrainageFeatures]


# ---------------------------------------------------------------------------
# Drainage health summary (city / zone level)
# ---------------------------------------------------------------------------

class DrainageHealthSummary(BaseModel):
    total_segments: int
    total_primary_km: float
    total_secondary_km: float
    total_tertiary_km: float
    total_network_km: float
    pct_silted_above_30pct: float = Field(description="% of segments with silt_fraction > 0.30")
    pct_encroached: float = Field(description="% of segments marked as encroached")
    pct_choke_points: float = Field(description="% of segments with culvert choke-points")
    mean_silt_fraction: float
    mean_capacity_m3s: float
    mean_design_capacity_m3s: float
    capacity_utilisation_pct: float = Field(description="mean_capacity / mean_design_capacity * 100")
    high_load_primary_segments: int = Field(description="Primary segments with load_index > 1.0 (overloaded)")


# ---------------------------------------------------------------------------
# Zone-level drainage statistics
# ---------------------------------------------------------------------------

class ZoneDrainageStat(BaseModel):
    zone: str
    cells: int
    mean_drain_capacity_mm_hr: float
    mean_silt_index: float
    mean_encroached_frac: float
    total_choke_points: int
    mean_primary_load_index: float
    flood_risk_score: float = Field(description="Mean flood probability at 100 mm rainfall")


# ---------------------------------------------------------------------------
# Intervention scenario request / response
# ---------------------------------------------------------------------------

class DrainageInterventionRequest(BaseModel):
    rain_24h_mm: float = Field(100.0, ge=0.0, le=500.0, description="24-hour rainfall scenario (mm)")
    peak_fraction: float = Field(0.4, ge=0.1, le=1.0, description="Peak 1-hour fraction of daily rain")
    antecedent_3day_mm: float = Field(30.0, ge=0.0, description="3-day antecedent rainfall (mm)")
    month: int = Field(9, ge=1, le=12, description="Month (1-12) for seasonality")
    drain_capacity_boost_pct: float = Field(
        0.0, ge=0.0, le=100.0,
        description="% increase in drain capacity (pipe upsizing / new drains)"
    )
    desilting: bool = Field(False, description="Apply city-wide / zone desilting programme")
    green_cover_increase: float = Field(
        0.0, ge=0.0, le=0.5,
        description="Fraction of impervious area converted to permeable / green surface"
    )
    fix_choke_points: bool = Field(
        False, description="Replace undersized culverts and remove choke points"
    )
    clear_encroachment: bool = Field(
        False, description="Remove encroachments restoring full drain width"
    )
    zone: str | None = Field(None, description="Limit intervention to this BBMP zone (None = city-wide)")


class DrainageInterventionResult(BaseModel):
    rain_24h_mm: float
    drain_capacity_boost_pct: float
    desilting: bool
    green_cover_increase: float
    fix_choke_points: bool
    clear_encroachment: bool
    zone: str | None

    # Flood impact
    total_cells: int
    baseline_cells_flooded: int
    scenario_cells_flooded: int
    cells_avoided: int
    baseline_people_at_risk: float
    scenario_people_at_risk: float
    people_protected: float
    flood_reduction_pct: float = Field(description="% reduction in flooded cells vs baseline")

    zone_summary: list[dict[str, Any]]
    top_risk_cells: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Drainage GeoJSON layer
# ---------------------------------------------------------------------------

class DrainageGeoJSONLayer(BaseModel):
    type: str = "FeatureCollection"
    features: list[dict[str, Any]] = Field(
        description="LineString features; one per drain segment, with hydraulic properties"
    )
