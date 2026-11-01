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
    confusion_matrix: ConfusionMatrix
    feature_importances: dict[str, float] = Field(default_factory=dict)
    training_sample_size: int
    validation_sample_size: int
    notes: str = ""


class SusceptibilityScoreRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class SusceptibilityScoreResponse(BaseModel):
    lat: float
    lon: float
    risk_score: float = Field(..., ge=0.0, le=1.0)
    risk_label: str = Field(description="low | medium | high | very_high")
    contributing_factors: dict[str, float] = Field(default_factory=dict)
