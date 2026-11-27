"""
Live Rainfall & Early-Warning Alert endpoints (P3)
──────────────────────────────────────────────────
  GET /live/rainfall – Fetch live + 3-day antecedent + forecast rainfall for Bengaluru
  GET /live/alerts   – Compare live (or simulated) rainfall against per-cell thresholds
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.schemas.live_rainfall import LiveAlertResponse, LiveRainfallResponse
from app.services.live_rainfall_service import live_rainfall_service
from app.services.ml_service import CITY_CENTER

router = APIRouter()


@router.get(
    "/rainfall",
    response_model=LiveRainfallResponse,
    summary="Fetch live & forecast rainfall for Bengaluru (Open-Meteo)",
)
async def get_live_rainfall(
    lat: Annotated[float, Query(ge=-90, le=90)] = CITY_CENTER[0],
    lon: Annotated[float, Query(ge=-180, le=180)] = CITY_CENTER[1],
    override_rain_mm: Annotated[
        float | None,
        Query(ge=0.0, le=500.0, description="Optional manual rainfall override (mm) for testing"),
    ] = None,
) -> LiveRainfallResponse:
    """
    Fetch recent 3-day antecedent rainfall and today's forecast from Open-Meteo.
    Falls back cleanly when offline, or accepts ``override_rain_mm`` for testing.
    """
    return await live_rainfall_service.fetch_rainfall(
        lat=lat,
        lon=lon,
        override_rain_mm=override_rain_mm,
    )


@router.get(
    "/alerts",
    response_model=LiveAlertResponse,
    summary="Live threshold exceedance & flood early-warning alerts",
)
async def get_live_alerts(
    lat: Annotated[float, Query(ge=-90, le=90)] = CITY_CENTER[0],
    lon: Annotated[float, Query(ge=-180, le=180)] = CITY_CENTER[1],
    override_rain_mm: Annotated[
        float | None,
        Query(ge=0.0, le=500.0, description="Optional manual rainfall override (mm) to test alerts"),
    ] = None,
    zone: Annotated[
        str | None,
        Query(description="Optional BBMP zone filter"),
    ] = None,
) -> LiveAlertResponse:
    """
    Compare live (or overridden) 24-hour rainfall against every cell's
    ``threshold_rain_mm`` and return a city-wide alert level
    (``GREEN`` / ``YELLOW`` / ``ORANGE`` / ``RED``), zone counts, and the
    most critical cells exceeding their threshold.
    """
    return await live_rainfall_service.get_live_alerts(
        lat=lat,
        lon=lon,
        override_rain_mm=override_rain_mm,
        zone=zone,
    )
