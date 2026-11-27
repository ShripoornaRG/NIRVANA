"""
Pydantic schemas for Susceptibility API.
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class SusceptibilityLayer(BaseModel):
    type: str = "FeatureCollection"
    features: list[dict[str, Any]] = Field(
        description="Each feature has a risk_score property in [0, 1]"
    )


class ConfusionMatrix(BaseModel):
    true_positive: int
    false_positive: int
    true_negative: int
    false_negative: int


class ModelMetricsResponse(BaseModel):
    model_type: str
    precision: float
    recall: float
    f1_score: float
    roc_auc: float | None = None
    pr_auc: float | None = None
    confusion_matrix: ConfusionMatrix
    feature_importances: dict[str, float] = Field(default_factory=dict)
    training_sample_size: int
    validation_sample_size: int
    notes: str = ""
    hotspot_recall_top10pct_100mm: float | None = None
    ablation: dict[str, float] = Field(default_factory=dict)


class SusceptibilityScoreRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    rain_24h_mm: float = Field(100.0, ge=0.0, le=500.0, description="24h rainfall in mm")
    drain_capacity_boost_pct: float = Field(0.0, ge=0.0, le=100.0, description="% increase in drain capacity")
    desilting: bool = Field(False, description="Simulate drain desilting")
    green_cover_increase: float = Field(0.0, ge=0.0, le=0.9, description="Fraction converted to green")
    fix_choke_points: bool = Field(False, description="Replace undersized culverts and choke points")
    clear_encroachment: bool = Field(False, description="Remove drain encroachments")


class SusceptibilityScoreResponse(BaseModel):
    lat: float
    lon: float
    risk_score: float = Field(..., ge=0.0, le=1.0)
    risk_label: str = Field(description="low | medium | high | very_high")
    flood_predicted: int = Field(0, description="1 if flood threshold reached, else 0")
    severity_class: int = Field(0, description="0 none, 1 minor, 2 moderate, 3 severe")
    confidence_score: float = Field(1.0, ge=0.0, le=1.0)
    nearest_cell_id: str | None = None
    zone: str | None = None
    contributing_factors: dict[str, float] = Field(default_factory=dict)


class WhatIfScenarioRequest(BaseModel):
    rain_24h_mm: float = Field(100.0, ge=0.0, le=500.0)
    peak_fraction: float = Field(0.4, ge=0.1, le=1.0)
    antecedent_3day_mm: float = Field(30.0, ge=0.0)
    month: int = Field(9, ge=1, le=12)
    drain_capacity_boost_pct: float = Field(0.0, ge=0.0, le=100.0)
    desilting: bool = False
    green_cover_increase: float = Field(0.0, ge=0.0, le=0.5)
    fix_choke_points: bool = Field(False, description="Replace undersized culverts and choke points")
    clear_encroachment: bool = Field(False, description="Remove drain encroachments")
    zone: str | None = None


class ZoneRiskSummary(BaseModel):
    zone: str
    mean_flood_prob: float
    high_risk_cells: int
    total_cells: int
    people_at_risk: float


class WhatIfScenarioResponse(BaseModel):
    rain_24h_mm: float
    drain_capacity_boost_pct: float
    desilting: bool
    green_cover_increase: float
    total_cells: int
    cells_flooded: int
    baseline_cells_flooded: int | None = None
    total_people_at_risk: float
    baseline_people_at_risk: float | None = None
    zone_summary: list[ZoneRiskSummary]
    top_risk_cells: list[dict[str, Any]]
