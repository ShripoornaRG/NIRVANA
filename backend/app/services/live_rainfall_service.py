"""
Live Rainfall & Early-Warning Alert Service (P3)
────────────────────────────────────────────────
Fetches live + 3-day antecedent + forecast rainfall for Bengaluru from
Open-Meteo (no API key required) and compares it against each grid cell's
``threshold_rain_mm`` and multi-day ML flood risk.
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any

import httpx

from app.schemas.live_rainfall import (
    AlertCell,
    DailyRainPoint,
    LiveAlertResponse,
    LiveRainfallResponse,
)
from app.schemas.risk_analysis import MultiDayRainRequest
from app.services.ml_service import CITY_CENTER, MLService, ml_service
from app.services.risk_analysis_service import risk_analysis_service
from app.services.threshold_service import threshold_service

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


class LiveRainfallService:
    """Service for live rainfall ingestion and threshold-based flood alerts."""

    def __init__(self) -> None:
        self.ml: MLService = ml_service

    async def fetch_rainfall(
        self,
        lat: float = CITY_CENTER[0],
        lon: float = CITY_CENTER[1],
        override_rain_mm: float | None = None,
    ) -> LiveRainfallResponse:
        """Fetch recent + forecast rainfall from Open-Meteo, with safe fallback."""
        now_iso = datetime.now(timezone.utc).isoformat()

        if override_rain_mm is not None:
            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            return LiveRainfallResponse(
                lat=lat,
                lon=lon,
                timezone="Asia/Kolkata",
                source="override",
                fetched_at=now_iso,
                today_rain_mm=round(override_rain_mm, 1),
                antecedent_3day_mm=30.0,
                peak_hourly_mm=round(override_rain_mm * 0.4, 1),
                daily_series=[
                    DailyRainPoint(date=today_str, precipitation_mm=round(override_rain_mm, 1))
                ],
            )

        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "precipitation_sum,precipitation_probability_max",
            "hourly": "precipitation",
            "past_days": 3,
            "forecast_days": 3,
            "timezone": "Asia/Kolkata",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(OPEN_METEO_URL, params=params)
                resp.raise_for_status()
                data = resp.json()

            daily = data.get("daily", {})
            dates = daily.get("time", [])
            precips = daily.get("precipitation_sum", [])
            probs = daily.get("precipitation_probability_max", [])

            series: list[DailyRainPoint] = []
            for idx, d_str in enumerate(dates):
                p_val = float(precips[idx]) if idx < len(precips) and precips[idx] is not None else 0.0
                prob_val = float(probs[idx]) if idx < len(probs) and probs[idx] is not None else None
                series.append(
                    DailyRainPoint(
                        date=str(d_str),
                        precipitation_mm=round(p_val, 2),
                        precipitation_probability_max=prob_val,
                    )
                )

            # past_days=3 puts today at index 3 (0, 1, 2 are prior 3 days)
            if len(series) >= 4:
                antecedent = sum(p.precipitation_mm for p in series[:3])
                today_rain = series[3].precipitation_mm
            elif series:
                antecedent = sum(p.precipitation_mm for p in series[:-1])
                today_rain = series[-1].precipitation_mm
            else:
                antecedent = 0.0
                today_rain = 0.0

            hourly_precips = data.get("hourly", {}).get("precipitation", [])
            # Today's 24h window if available (hours 72..96)
            if len(hourly_precips) >= 96:
                today_hourly = [float(x or 0.0) for x in hourly_precips[72:96]]
            else:
                today_hourly = [float(x or 0.0) for x in hourly_precips[-24:]]
            peak_hr = max(today_hourly) if today_hourly else today_rain * 0.4

            return LiveRainfallResponse(
                lat=lat,
                lon=lon,
                timezone=str(data.get("timezone", "Asia/Kolkata")),
                source="open-meteo-live",
                fetched_at=now_iso,
                today_rain_mm=round(today_rain, 2),
                antecedent_3day_mm=round(antecedent, 2),
                peak_hourly_mm=round(peak_hr, 2),
                daily_series=series,
            )
        except Exception as exc:
            logger.warning("Open-Meteo live fetch failed (%s); using offline fallback.", exc)
            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            return LiveRainfallResponse(
                lat=lat,
                lon=lon,
                timezone="Asia/Kolkata",
                source="offline-fallback",
                fetched_at=now_iso,
                today_rain_mm=0.0,
                antecedent_3day_mm=15.0,
                peak_hourly_mm=0.0,
                daily_series=[DailyRainPoint(date=today_str, precipitation_mm=0.0)],
            )

    async def get_live_alerts(
        self,
        lat: float = CITY_CENTER[0],
        lon: float = CITY_CENTER[1],
        override_rain_mm: float | None = None,
        zone: str | None = None,
    ) -> LiveAlertResponse:
        """Compare live/forecast rainfall against per-cell thresholds and ML risk."""
        weather = await self.fetch_rainfall(lat=lat, lon=lon, override_rain_mm=override_rain_mm)
        rain_mm = weather.today_rain_mm

        # Build daily sequence for multi-day risk (split antecedent across 3 days + today)
        ant_day = round(weather.antecedent_3day_mm / 3.0, 2)
        md_res = risk_analysis_service.multi_day_risk(
            MultiDayRainRequest(
                daily_rain_mm=[ant_day, ant_day, ant_day, rain_mm],
                zone=zone,
            )
        )

        # Threshold exceedance check
        thresh_df = threshold_service._compute_all_thresholds_df()
        if zone and not thresh_df.empty:
            thresh_df = thresh_df[thresh_df["zone"] == zone]

        scen_df = risk_analysis_service._scenario_df(
            rain_mm=rain_mm,
            antecedent_3day_mm=weather.antecedent_3day_mm,
            zone=zone,
        )
        prob_map = (
            dict(zip(scen_df["cell_id"], scen_df["flood_probability"]))
            if not scen_df.empty
            else {}
        )

        exceeding_cells: list[AlertCell] = []
        zone_counts: dict[str, dict[str, Any]] = {}

        if not thresh_df.empty:
            for _, row in thresh_df.iterrows():
                cid = str(row["cell_id"])
                z_name = str(row["zone"])
                t_mm = float(row["threshold_rain_mm"])
                exceeds = rain_mm >= t_mm

                z_entry = zone_counts.setdefault(
                    z_name,
                    {"zone": z_name, "total_cells": 0, "cells_exceeding_threshold": 0},
                )
                z_entry["total_cells"] += 1
                if exceeds:
                    z_entry["cells_exceeding_threshold"] += 1
                    prob = float(prob_map.get(cid, 0.35))
                    exceeding_cells.append(
                        AlertCell(
                            cell_id=cid,
                            lat=float(row["lat"]),
                            lon=float(row["lon"]),
                            zone=z_name,
                            threshold_rain_mm=round(t_mm, 1),
                            forecast_rain_mm=round(rain_mm, 1),
                            exceedance_mm=round(rain_mm - t_mm, 1),
                            flood_probability=round(prob, 4),
                            risk_label=MLService.score_to_label(prob),
                        )
                    )

        exceeding_cells.sort(key=lambda c: (-c.exceedance_mm, -c.flood_probability))
        n_exceed = len(exceeding_cells)

        if n_exceed >= 200:
            alert_level = "RED"
        elif n_exceed >= 50:
            alert_level = "ORANGE"
        elif n_exceed >= 1:
            alert_level = "YELLOW"
        else:
            alert_level = "GREEN"

        zone_alerts = sorted(
            zone_counts.values(),
            key=lambda z: -z["cells_exceeding_threshold"],
        )

        return LiveAlertResponse(
            alert_level=alert_level,
            weather=weather,
            total_cells=len(thresh_df),
            cells_exceeding_threshold=n_exceed,
            cells_at_risk_model=md_res.cells_at_risk,
            people_at_risk=md_res.people_at_risk,
            zone_alerts=zone_alerts,
            top_alert_cells=exceeding_cells[:30],
        )


live_rainfall_service = LiveRainfallService()
