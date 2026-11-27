"""
Risk Analysis Service (P1 + P2)
───────────────────────────────
Implements:
  P1:
    1. Multi-day rainfall accumulation risk (antecedent 3-day soil saturation + forecast rain)
    2. Flood onset timing estimate (hours until drain capacity + ponding buffer saturate)
  P2:
    3. Lake overflow risk assessment (clusters of cells near lakes with high overflow_index)
    4. Drain priority maintenance ranking for BBMP (silt, encroachment, choke points, capacity deficit)
    5. Rainfall-to-risk curve (20 → 300 mm) city-wide and per zone
    6. Equity / compound vulnerability index (flood risk + hospital distance + population density)
"""

from __future__ import annotations

import logging
import math
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.risk_analysis import (
    CellOnsetTiming,
    DrainPriorityItem,
    DrainPriorityResponse,
    EquityResponse,
    FloodOnsetRequest,
    LakeOverflowRequest,
    LakeOverflowResponse,
    LakeRisk,
    MultiDayCellRisk,
    MultiDayRainRequest,
    MultiDayRiskResponse,
    OnsetTimingResponse,
    ReturnPeriodCell,
    ReturnPeriodResponse,
    RiskCurvePoint,
    RiskCurveResponse,
    VulnerabilityCell,
    ZoneRiskCurve,
)
from app.services.drainage_service import drainage_service
from app.services.ml_service import MLService, ml_service
from app.services.threshold_service import threshold_service

logger = logging.getLogger(__name__)

FLOOD_PROB_THRESHOLD = 0.265
RISK_CURVE_RAIN_MM = [20.0, 40.0, 60.0, 80.0, 100.0, 120.0, 150.0, 180.0, 200.0, 250.0, 300.0]


class RiskAnalysisService:
    """Service layer for P1 and P2 flood risk analytics."""

    def __init__(self) -> None:
        self.ml: MLService = ml_service
        self._risk_curve_cache: dict[str | None, RiskCurveResponse] = {}

    # ------------------------------------------------------------------
    # Helper: run or interpolate scenario DataFrame for any rainfall
    # ------------------------------------------------------------------

    def _scenario_df(
        self,
        rain_mm: float,
        antecedent_3day_mm: float = 30.0,
        peak_fraction: float = 0.4,
        zone: str | None = None,
    ) -> pd.DataFrame:
        grid = self.ml.grid_df
        cells = (
            list(grid[grid["zone"] == zone]["cell_id"])
            if zone and not grid.empty
            else None
        )
        predictor = self.ml.get_predictor()
        if predictor is not None:
            try:
                df = predictor.scenario(
                    rain_24h_mm=rain_mm,
                    peak_fraction=peak_fraction,
                    antecedent_3day_mm=antecedent_3day_mm,
                    month=9,
                    cells=cells,
                )
                return df
            except Exception as exc:
                logger.warning("Predictor failed in RiskAnalysisService (%s); using tabular fallback.", exc)

        # Tabular fallback with linear interpolation between 50/100/150/200 mm
        scores = self.ml.scores_df
        if scores.empty or "scenario_rain_24h_mm" not in scores.columns:
            df = self.ml._fallback_scenario_df(rain_mm)
            if cells:
                df = df[df["cell_id"].isin(cells)]
            return df

        piv = scores.pivot_table(
            index="cell_id",
            columns="scenario_rain_24h_mm",
            values="flood_probability",
            aggfunc="first",
        )
        avail = sorted([float(c) for c in piv.columns if isinstance(c, (int, float))])
        if not avail:
            df = self.ml._fallback_scenario_df(rain_mm)
            if cells:
                df = df[df["cell_id"].isin(cells)]
            return df

        if rain_mm <= avail[0]:
            probs = piv[avail[0]] * (rain_mm / max(avail[0], 1.0))
        elif rain_mm >= avail[-1]:
            # Gentle extrapolation capped at 1.0
            extra = (rain_mm - avail[-1]) / 100.0 * 0.15
            probs = (piv[avail[-1]] + extra).clip(upper=1.0)
        else:
            lo = max(r for r in avail if r <= rain_mm)
            hi = min(r for r in avail if r >= rain_mm)
            if lo == hi:
                probs = piv[lo]
            else:
                w = (rain_mm - lo) / (hi - lo)
                probs = piv[lo] * (1.0 - w) + piv[hi] * w

        base = grid[["cell_id", "lat", "lon", "zone", "pop_density_per_km2", "dist_hospital_km"]].copy()
        if cells:
            base = base[base["cell_id"].isin(cells)]
        base["flood_probability"] = base["cell_id"].map(probs).fillna(0.05).clip(0.0, 1.0).round(4)
        base["flood_predicted"] = (base["flood_probability"] >= FLOOD_PROB_THRESHOLD).astype(int)
        base["severity_class"] = np.where(
            base["flood_probability"] >= 0.65,
            3,
            np.where(
                base["flood_probability"] >= 0.40,
                2,
                np.where(base["flood_probability"] >= FLOOD_PROB_THRESHOLD, 1, 0),
            ),
        )
        base["confidence_score"] = 0.85
        base["people_at_risk"] = (base["flood_probability"] * base["pop_density_per_km2"]).round(0)
        return base

    # ------------------------------------------------------------------
    # P1.1: Multi-day rainfall accumulation risk
    # ------------------------------------------------------------------

    def multi_day_risk(self, req: MultiDayRainRequest) -> MultiDayRiskResponse:
        daily = req.daily_rain_mm
        prior_days = daily[:-1]
        # Up to 3 prior days for antecedent_3day_mm
        antecedent_3day = float(sum(prior_days[-3:]))
        antecedent_total = float(sum(prior_days))
        forecast_rain = float(daily[-1])
        total_rain = float(sum(daily))

        predictor = self.ml.get_predictor()
        df = self._scenario_df(
            rain_mm=forecast_rain,
            antecedent_3day_mm=antecedent_3day,
            zone=req.zone,
        )

        # If we used tabular fallback (no live predictor), apply antecedent saturation boost
        if predictor is None and antecedent_3day > 0 and not df.empty:
            boost = min(0.15, antecedent_3day * 0.002)
            df = df.copy()
            df["flood_probability"] = (df["flood_probability"] + boost).clip(upper=1.0).round(4)
            df["flood_predicted"] = (df["flood_probability"] >= FLOOD_PROB_THRESHOLD).astype(int)
            df["people_at_risk"] = (df["flood_probability"] * df["pop_density_per_km2"]).round(0)

        if df.empty:
            return MultiDayRiskResponse(
                days=len(daily),
                total_rain_mm=round(total_rain, 1),
                antecedent_3day_mm=round(antecedent_3day, 1),
                forecast_rain_mm=round(forecast_rain, 1),
                cells_at_risk=0,
                total_cells=0,
                people_at_risk=0.0,
                zone_summary=[],
                high_risk_cells=[],
            )

        if "people_at_risk" not in df.columns:
            df["people_at_risk"] = (df["flood_probability"] * df["pop_density_per_km2"]).round(0)

        zone_summary: list[dict[str, Any]] = []
        for z, grp in df.groupby("zone"):
            zone_summary.append(
                {
                    "zone": str(z),
                    "cells_at_risk": int(grp["flood_predicted"].sum()),
                    "total_cells": len(grp),
                    "mean_flood_prob": round(float(grp["flood_probability"].mean()), 4),
                    "people_at_risk": round(float(grp["people_at_risk"].sum()), 0),
                }
            )
        zone_summary.sort(key=lambda x: -x["mean_flood_prob"])

        top_df = df.sort_values("flood_probability", ascending=False).head(20)
        high_risk_cells = [
            MultiDayCellRisk(
                cell_id=str(r["cell_id"]),
                lat=float(r["lat"]),
                lon=float(r["lon"]),
                zone=str(r["zone"]),
                flood_probability=round(float(r["flood_probability"]), 4),
                flood_predicted=int(r["flood_predicted"]),
                severity_class=int(r.get("severity_class", 0)),
                risk_label=MLService.score_to_label(float(r["flood_probability"])),
                antecedent_load=round(antecedent_total, 1),
            )
            for _, r in top_df.iterrows()
        ]

        return MultiDayRiskResponse(
            days=len(daily),
            total_rain_mm=round(total_rain, 1),
            antecedent_3day_mm=round(antecedent_3day, 1),
            forecast_rain_mm=round(forecast_rain, 1),
            cells_at_risk=int(df["flood_predicted"].sum()),
            total_cells=len(df),
            people_at_risk=round(float(df["people_at_risk"].sum()), 0),
            zone_summary=zone_summary,
            high_risk_cells=high_risk_cells,
        )

    # ------------------------------------------------------------------
    # P1.2: Flood onset timing estimate
    # ------------------------------------------------------------------

    def flood_onset_timing(self, req: FloodOnsetRequest) -> OnsetTimingResponse:
        grid = self.ml.grid_df
        if grid.empty:
            return OnsetTimingResponse(
                rain_24h_mm=req.rain_24h_mm,
                critical_cells=0,
                mean_hours_to_onset=0.0,
                cells=[],
            )

        scen_df = self._scenario_df(
            rain_mm=req.rain_24h_mm,
            peak_fraction=req.peak_fraction,
            zone=req.zone,
        )
        thresh_df = threshold_service._compute_all_thresholds_df()
        thresh_map = (
            dict(zip(thresh_df["cell_id"], thresh_df["threshold_rain_mm"]))
            if not thresh_df.empty
            else {}
        )

        merged = pd.merge(
            scen_df[scen_df["flood_predicted"] == 1],
            grid[["cell_id", "drain_capacity_mm_hr", "drain_silt_index", "impervious_frac", "low_lying_m"]],
            on="cell_id",
            how="inner",
        )

        peak_rain_rate = req.rain_24h_mm * req.peak_fraction
        onset_cells: list[CellOnsetTiming] = []

        for _, row in merged.iterrows():
            cid = str(row["cell_id"])
            drain_cap = float(row.get("drain_capacity_mm_hr", 6.0))
            silt = float(row.get("drain_silt_index", 0.5))
            imperv = float(row.get("impervious_frac", 0.6))
            low_lying = float(row.get("low_lying_m", 0.0))

            effective_cap = drain_cap * (1.0 - 0.45 * silt)
            runoff_rate = peak_rain_rate * (0.35 + 0.65 * imperv)
            excess = max(0.0, runoff_rate - effective_cap)

            if excess <= 0.0:
                # Even if hourly peak doesn't exceed nominal pipe capacity,
                # model predicts flooding (e.g. backflow / lake overflow / cumulative saturation)
                hours = 12.0
            else:
                ponding_cap = max(1.0, max(0.0, low_lying) * 15.0)
                hours = float(np.clip(ponding_cap / excess, 0.25, 24.0))

            if hours <= 1.5:
                label = "Immediate (<1.5h)"
            elif hours <= 4.0:
                label = "Rapid (1.5–4h)"
            elif hours <= 8.0:
                label = "Moderate (4–8h)"
            else:
                label = "Gradual (>8h)"

            onset_cells.append(
                CellOnsetTiming(
                    cell_id=cid,
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                    zone=str(row["zone"]),
                    threshold_rain_mm=round(float(thresh_map.get(cid, req.rain_24h_mm)), 1),
                    hours_to_onset=round(hours, 2),
                    onset_risk_label=label,
                    drain_capacity_mm_hr=round(drain_cap, 2),
                    excess_mm_hr=round(excess, 2),
                )
            )

        onset_cells.sort(key=lambda c: c.hours_to_onset)
        mean_hrs = (
            round(float(np.mean([c.hours_to_onset for c in onset_cells])), 2)
            if onset_cells
            else 0.0
        )

        return OnsetTimingResponse(
            rain_24h_mm=req.rain_24h_mm,
            critical_cells=len(onset_cells),
            mean_hours_to_onset=mean_hrs,
            cells=onset_cells,
        )

    # ------------------------------------------------------------------
    # P2.1: Lake overflow risk
    # ------------------------------------------------------------------

    def lake_overflow_risk(self, req: LakeOverflowRequest) -> LakeOverflowResponse:
        grid = self.ml.grid_df
        if grid.empty:
            return LakeOverflowResponse(
                rain_mm=req.rain_mm,
                lakes_at_risk=0,
                total_affected_cells=0,
                total_people_at_risk=0.0,
                lake_risks=[],
            )

        scen_df = self._scenario_df(rain_mm=req.rain_mm)
        merged = pd.merge(
            scen_df,
            grid[["cell_id", "dist_lake_km", "nearest_lake_area_ha", "lakes_within_2km"]],
            on="cell_id",
            how="inner",
        )

        # Recompute lake_overflow_index matching ml/src/features.py
        excess_rain = np.maximum(0.0, req.rain_mm - 60.0)
        merged["lake_overflow_index"] = (
            excess_rain
            * np.log1p(merged["nearest_lake_area_ha"].clip(lower=0.0))
            * np.exp(-merged["dist_lake_km"].clip(lower=0.0))
        )

        near_lake = merged[
            (merged["dist_lake_km"] < 2.0) & (merged["lake_overflow_index"] > 0.5)
        ].copy()

        if near_lake.empty:
            return LakeOverflowResponse(
                rain_mm=req.rain_mm,
                lakes_at_risk=0,
                total_affected_cells=0,
                total_people_at_risk=0.0,
                lake_risks=[],
            )

        # Cluster by rounded lat/lon (2 decimals ≈ 1.1 km) + nearest_lake_area_ha
        near_lake["cluster_lat"] = near_lake["lat"].round(2)
        near_lake["cluster_lon"] = near_lake["lon"].round(2)

        lake_risks: list[LakeRisk] = []
        for (clat, clon), grp in near_lake.groupby(["cluster_lat", "cluster_lon"]):
            max_idx = float(grp["lake_overflow_index"].max())
            area_ha = float(grp["nearest_lake_area_ha"].max())
            aff_cells = len(grp)
            aff_people = float(grp["people_at_risk"].sum()) if "people_at_risk" in grp.columns else 0.0

            if max_idx >= 100.0:
                label = "Critical"
            elif max_idx >= 40.0:
                label = "High"
            elif max_idx >= 10.0:
                label = "Moderate"
            else:
                label = "Low"

            zones_str = "/".join(sorted(grp["zone"].astype(str).unique())[:2])
            lake_risks.append(
                LakeRisk(
                    lake_name=f"Lake Cluster ({zones_str} {clat:.2f}°N, {clon:.2f}°E)",
                    lat=float(clat),
                    lon=float(clon),
                    lake_area_ha=round(area_ha, 1),
                    overflow_index=round(max_idx, 2),
                    affected_cells=aff_cells,
                    affected_people=round(aff_people, 0),
                    risk_label=label,
                )
            )

        lake_risks.sort(key=lambda lk: -lk.overflow_index)
        at_risk = [lk for lk in lake_risks if lk.overflow_index > 1.0]

        return LakeOverflowResponse(
            rain_mm=req.rain_mm,
            lakes_at_risk=len(at_risk),
            total_affected_cells=len(near_lake),
            total_people_at_risk=round(float(near_lake["people_at_risk"].sum()), 0),
            lake_risks=lake_risks[:50],
        )

    # ------------------------------------------------------------------
    # P2.2: Drain priority maintenance ranking
    # ------------------------------------------------------------------

    def drain_priority_list(
        self,
        drain_type: str | None = None,
        top_n: int = 200,
    ) -> DrainPriorityResponse:
        seg = drainage_service.segments_df
        if seg.empty:
            return DrainPriorityResponse(
                total_segments_assessed=0,
                critical_count=0,
                high_count=0,
                medium_count=0,
                segments=[],
            )

        df = seg.copy()
        if drain_type:
            df = df[df["drain_type"] == drain_type]

        if df.empty:
            return DrainPriorityResponse(
                total_segments_assessed=0,
                critical_count=0,
                high_count=0,
                medium_count=0,
                segments=[],
            )

        design_cap = df["design_capacity_m3s"].clip(lower=0.001)
        deficit_pct = ((1.0 - df["capacity_m3s"] / design_cap) * 100.0).clip(lower=0.0, upper=100.0)
        df["capacity_deficit_pct"] = deficit_pct
        df["priority_score"] = (
            df["silt_fraction"] * 0.35
            + df["encroached"] * 0.25
            + df["choke_point"] * 0.20
            + (deficit_pct / 100.0) * 0.20
        ).round(4)

        total_assessed = len(df)
        critical_count = int((df["priority_score"] >= 0.55).sum())
        high_count = int(((df["priority_score"] >= 0.35) & (df["priority_score"] < 0.55)).sum())
        medium_count = int(((df["priority_score"] >= 0.20) & (df["priority_score"] < 0.35)).sum())

        top_df = df.sort_values("priority_score", ascending=False).head(top_n).copy()

        # Assign nearest zone via grid_cells coordinates
        grid = self.ml.grid_df
        zones: list[str | None] = [None] * len(top_df)
        if not grid.empty:
            g_coords = np.column_stack((grid["lat"].to_numpy(), grid["lon"].to_numpy()))
            g_zones = grid["zone"].to_numpy()
            mid_lat = ((top_df["start_lat"] + top_df["end_lat"]) / 2.0).to_numpy()
            mid_lon = ((top_df["start_lon"] + top_df["end_lon"]) / 2.0).to_numpy()
            for i in range(len(top_df)):
                d2 = (g_coords[:, 0] - mid_lat[i]) ** 2 + (g_coords[:, 1] - mid_lon[i]) ** 2
                zones[i] = str(g_zones[int(np.argmin(d2))])

        items: list[DrainPriorityItem] = []
        for rank_idx, (_, row) in enumerate(top_df.iterrows(), start=1):
            silt = float(row["silt_fraction"])
            enc = int(row["encroached"])
            choke = int(row["choke_point"])
            if silt > 0.4:
                action = "Desilt urgently"
            elif enc == 1:
                action = "Clear encroachment"
            elif choke == 1:
                action = "Replace culvert"
            else:
                action = "Inspect & maintain"

            items.append(
                DrainPriorityItem(
                    rank=rank_idx,
                    segment_id=str(row["segment_id"]),
                    drain_id=str(row["drain_id"]),
                    drain_type=str(row["drain_type"]),
                    zone=zones[rank_idx - 1],
                    start_lat=float(row["start_lat"]),
                    start_lon=float(row["start_lon"]),
                    end_lat=float(row["end_lat"]),
                    end_lon=float(row["end_lon"]),
                    priority_score=float(row["priority_score"]),
                    silt_fraction=round(silt, 3),
                    encroached=enc,
                    choke_point=choke,
                    capacity_m3s=round(float(row["capacity_m3s"]), 3),
                    design_capacity_m3s=round(float(row["design_capacity_m3s"]), 3),
                    capacity_deficit_pct=round(float(row["capacity_deficit_pct"]), 1),
                    action_recommended=action,
                )
            )

        return DrainPriorityResponse(
            total_segments_assessed=total_assessed,
            critical_count=critical_count,
            high_count=high_count,
            medium_count=medium_count,
            segments=items,
        )

    # ------------------------------------------------------------------
    # P2.3: Rainfall-to-risk curve
    # ------------------------------------------------------------------

    def risk_curve(self, zone: str | None = None) -> RiskCurveResponse:
        if zone in self._risk_curve_cache:
            return self._risk_curve_cache[zone]

        city_curve: list[RiskCurvePoint] = []
        zone_map: dict[str, list[RiskCurvePoint]] = {}

        for r_mm in RISK_CURVE_RAIN_MM:
            df = self._scenario_df(rain_mm=r_mm, zone=zone)
            if df.empty:
                city_curve.append(
                    RiskCurvePoint(rain_mm=r_mm, cells_flooded=0, pct_flooded=0.0, people_at_risk=0.0)
                )
                continue

            if "people_at_risk" not in df.columns:
                df["people_at_risk"] = (df["flood_probability"] * df["pop_density_per_km2"]).round(0)

            n_total = len(df)
            flooded = int(df["flood_predicted"].sum())
            people = float(df["people_at_risk"].sum())
            city_curve.append(
                RiskCurvePoint(
                    rain_mm=r_mm,
                    cells_flooded=flooded,
                    pct_flooded=round(100.0 * flooded / max(n_total, 1), 1),
                    people_at_risk=round(people, 0),
                )
            )

            for z, grp in df.groupby("zone"):
                z_str = str(z)
                z_flooded = int(grp["flood_predicted"].sum())
                z_people = float(grp["people_at_risk"].sum())
                zone_map.setdefault(z_str, []).append(
                    RiskCurvePoint(
                        rain_mm=r_mm,
                        cells_flooded=z_flooded,
                        pct_flooded=round(100.0 * z_flooded / max(len(grp), 1), 1),
                        people_at_risk=round(z_people, 0),
                    )
                )

        zone_curves = [
            ZoneRiskCurve(zone=z, points=pts)
            for z, pts in sorted(zone_map.items())
        ]

        res = RiskCurveResponse(
            rain_values_mm=RISK_CURVE_RAIN_MM,
            city_curve=city_curve,
            zone_curves=zone_curves,
        )
        self._risk_curve_cache[zone] = res
        return res

    # ------------------------------------------------------------------
    # P2.4: Equity / compound vulnerability index
    # ------------------------------------------------------------------

    def equity_vulnerability_index(self, rain_mm: float = 100.0) -> EquityResponse:
        df = self._scenario_df(rain_mm=rain_mm)
        if df.empty:
            return EquityResponse(
                total_cells=0,
                highly_vulnerable_cells=0,
                zones_ranked=[],
                top_vulnerable_cells=[],
            )

        df = df.copy()

        def _minmax(s: pd.Series) -> pd.Series:
            lo, hi = float(s.min()), float(s.max())
            if hi <= lo:
                return pd.Series(0.0, index=s.index)
            return (s - lo) / (hi - lo)

        flood_norm = _minmax(df["flood_probability"])
        access_norm = _minmax(df["dist_hospital_km"])
        pop_norm = _minmax(df["pop_density_per_km2"])

        df["vulnerability_index"] = (
            flood_norm * 0.45 + access_norm * 0.30 + pop_norm * 0.25
        ).round(4)

        df["flood_rank"] = df["flood_probability"].rank(ascending=False, method="min").astype(int)
        df["access_rank"] = df["dist_hospital_km"].rank(ascending=False, method="min").astype(int)
        df["pop_rank"] = df["pop_density_per_km2"].rank(ascending=False, method="min").astype(int)

        def _vuln_label(v: float) -> str:
            if v >= 0.7:
                return "Extreme"
            if v >= 0.5:
                return "High"
            if v >= 0.3:
                return "Moderate"
            return "Low"

        df["vulnerability_label"] = df["vulnerability_index"].apply(_vuln_label)

        highly_vulnerable = int((df["vulnerability_index"] >= 0.5).sum())

        zones_ranked: list[dict[str, Any]] = []
        for z, grp in df.groupby("zone"):
            zones_ranked.append(
                {
                    "zone": str(z),
                    "total_cells": len(grp),
                    "mean_vulnerability_index": round(float(grp["vulnerability_index"].mean()), 4),
                    "highly_vulnerable_cells": int((grp["vulnerability_index"] >= 0.5).sum()),
                    "mean_flood_prob": round(float(grp["flood_probability"].mean()), 4),
                    "mean_dist_hospital_km": round(float(grp["dist_hospital_km"].mean()), 2),
                }
            )
        zones_ranked.sort(key=lambda x: -x["mean_vulnerability_index"])

        top_df = df.sort_values("vulnerability_index", ascending=False).head(30)
        top_cells = [
            VulnerabilityCell(
                cell_id=str(r["cell_id"]),
                lat=float(r["lat"]),
                lon=float(r["lon"]),
                zone=str(r["zone"]),
                flood_probability=round(float(r["flood_probability"]), 4),
                pop_density_per_km2=round(float(r["pop_density_per_km2"]), 1),
                dist_hospital_km=round(float(r["dist_hospital_km"]), 2),
                vulnerability_index=float(r["vulnerability_index"]),
                flood_rank=int(r["flood_rank"]),
                access_rank=int(r["access_rank"]),
                pop_rank=int(r["pop_rank"]),
                vulnerability_label=str(r["vulnerability_label"]),
            )
            for _, r in top_df.iterrows()
        ]

        return EquityResponse(
            total_cells=len(df),
            highly_vulnerable_cells=highly_vulnerable,
            zones_ranked=zones_ranked,
            top_vulnerable_cells=top_cells,
        )

    # ------------------------------------------------------------------
    # Historical flood return period
    # ------------------------------------------------------------------

    def return_period(
        self,
        zone: str | None = None,
        top_n: int = 100,
    ) -> ReturnPeriodResponse:
        grid = self.ml.grid_df
        if grid.empty:
            return ReturnPeriodResponse(
                total_cells=0,
                annual_flood_cells=0,
                frequent_flood_cells=0,
                median_return_period_years=0.0,
                zone_summary=[],
                cells=[],
            )

        thresh_df = threshold_service._compute_all_thresholds_df()
        thresh_map = (
            dict(zip(thresh_df["cell_id"], thresh_df["threshold_rain_mm"]))
            if not thresh_df.empty
            else {}
        )

        df = grid.copy()
        if zone:
            df = df[df["zone"] == zone]

        if df.empty:
            return ReturnPeriodResponse(
                total_cells=0,
                annual_flood_cells=0,
                frequent_flood_cells=0,
                median_return_period_years=0.0,
                zone_summary=[],
                cells=[],
            )

        records: list[ReturnPeriodCell] = []
        zone_rows: list[dict[str, Any]] = []

        for _, row in df.iterrows():
            cid = str(row["cell_id"])
            hist_cnt = int(row.get("hist_flood_count_2015_24", 0))
            t_mm = float(thresh_map.get(cid, 150.0))

            # Historical 10-year empirical annual probability (2015-2024)
            hist_annual = min(0.95, hist_cnt / 10.0)
            # Rainfall-threshold annual exceedance probability (Bengaluru monsoon ~120mm 90th pct)
            model_annual = float(np.exp(-((max(0.0, t_mm - 45.0) / 70.0) ** 1.4)))
            annual_prob = float(np.clip(0.55 * model_annual + 0.45 * hist_annual, 0.02, 0.98))

            ret_yrs = round(1.0 / annual_prob, 2)
            exp_days = round(annual_prob * 1.4, 2)

            if ret_yrs <= 2.0:
                band = "Annual (≤2 yr)"
            elif ret_yrs <= 5.0:
                band = "Frequent (2–5 yr)"
            elif ret_yrs <= 15.0:
                band = "Moderate (5–15 yr)"
            elif ret_yrs <= 30.0:
                band = "Rare (15–30 yr)"
            else:
                band = "Very Rare (>30 yr)"

            records.append(
                ReturnPeriodCell(
                    cell_id=cid,
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                    zone=str(row["zone"]),
                    hist_flood_count_2015_24=hist_cnt,
                    threshold_rain_mm=round(t_mm, 1),
                    annual_exceedance_prob=round(annual_prob, 4),
                    expected_flood_days_per_year=exp_days,
                    return_period_years=ret_yrs,
                    return_period_band=band,
                )
            )
            zone_rows.append(
                {
                    "zone": str(row["zone"]),
                    "return_period_years": ret_yrs,
                    "annual_exceedance_prob": annual_prob,
                    "expected_flood_days_per_year": exp_days,
                }
            )

        records.sort(key=lambda r: (r.return_period_years, -r.hist_flood_count_2015_24))

        all_ret = np.asarray([r.return_period_years for r in records], dtype=float)
        annual_cnt = sum(1 for r in records if r.return_period_years <= 2.0)
        freq_cnt = sum(1 for r in records if 2.0 < r.return_period_years <= 5.0)

        z_df = pd.DataFrame(zone_rows)
        zone_summary: list[dict[str, Any]] = []
        if not z_df.empty:
            for z, grp in z_df.groupby("zone"):
                zone_summary.append(
                    {
                        "zone": str(z),
                        "total_cells": len(grp),
                        "median_return_period_years": round(float(grp["return_period_years"].median()), 2),
                        "mean_annual_exceedance_prob": round(float(grp["annual_exceedance_prob"].mean()), 4),
                        "annual_flood_cells": int((grp["return_period_years"] <= 2.0).sum()),
                    }
                )
            zone_summary.sort(key=lambda x: x["median_return_period_years"])

        return ReturnPeriodResponse(
            total_cells=len(records),
            annual_flood_cells=annual_cnt,
            frequent_flood_cells=freq_cnt,
            median_return_period_years=round(float(np.median(all_ret)), 2),
            zone_summary=zone_summary,
            cells=records[:top_n],
        )


risk_analysis_service = RiskAnalysisService()
