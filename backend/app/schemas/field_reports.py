"""
Pydantic schemas for Crowdsourced / Field Flood Report Ingestion.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class FieldFloodReportCreate(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    depth_cm: float = Field(..., ge=0.0, le=500.0, description="Observed waterlogging depth in cm")
    rain_24h_mm: float = Field(100.0, ge=0.0, le=500.0, description="Local 24h rainfall context in mm")
    reporter_type: str = Field("citizen", description="citizen | field_team | sensor")
    notes: str | None = Field(None, max_length=500)
    photo_url: str | None = Field(None, max_length=500)


class FieldFloodReportRecord(BaseModel):
    report_id: str
    reported_at: str
    lat: float
    lon: float
    depth_cm: float
    rain_24h_mm: float
    reporter_type: str
    notes: str | None = None
    photo_url: str | None = None
    nearest_cell_id: str | None = None
    zone: str | None = None
    model_risk_score: float
    model_risk_label: str
    model_flood_predicted: int
    threshold_rain_mm: float | None = None
    model_agreement: bool = Field(
        description="True if observed flooding (depth_cm >= 15) matches model_flood_predicted"
    )


class FieldFloodReportListResponse(BaseModel):
    total: int
    agreement_rate_pct: float
    reports: list[FieldFloodReportRecord]
