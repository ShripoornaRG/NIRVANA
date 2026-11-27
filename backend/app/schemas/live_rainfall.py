"""
Pydantic schemas for P3 Live Rainfall & Early-Warning Alert API.
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class DailyRainPoint(BaseModel):
    date: str
    precipitation_mm: float
    precipitation_probability_max: float | None = None


class LiveRainfallResponse(BaseModel):
    lat: float
    lon: float
    timezone: str
    source: str = Field(description="open-meteo-live | override | offline-fallback")
    fetched_at: str
    today_rain_mm: float
    antecedent_3day_mm: float
    peak_hourly_mm: float
    daily_series: list[DailyRainPoint]


class AlertCell(BaseModel):
    cell_id: str
    lat: float
    lon: float
    zone: str
    threshold_rain_mm: float
    forecast_rain_mm: float
    exceedance_mm: float = Field(description="forecast_rain_mm - threshold_rain_mm")
    flood_probability: float
    risk_label: str


class LiveAlertResponse(BaseModel):
    alert_level: str = Field(description="GREEN | YELLOW | ORANGE | RED")
    weather: LiveRainfallResponse
    total_cells: int
    cells_exceeding_threshold: int
    cells_at_risk_model: int
    people_at_risk: float
    zone_alerts: list[dict[str, Any]]
    top_alert_cells: list[AlertCell]
