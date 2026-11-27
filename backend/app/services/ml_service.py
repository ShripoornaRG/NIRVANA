"""
Machine Learning Service
────────────────────────
Integrates the trained Flood Intelligence ML model with the FastAPI backend.
Loads:
  - ml/outputs/metrics.json (evaluation metrics, confusion matrix, feature importances)
  - ml/outputs/cell_risk_scores.csv (precomputed scenarios for 50/100/150/200 mm)
  - ml/data/processed/grid_cells.csv (881 spatial grid cells)
  - ml/models/flood_model.joblib (trained classifiers & feature pipeline)
"""

from __future__ import annotations

import json
import logging
import math
import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Base coordinates for Bengaluru
CITY_CENTER = (12.9716, 77.5946)
LAT0, LON0 = CITY_CENTER
KM_PER_DEG_LAT = 110.57
KM_PER_DEG_LON = 111.32 * math.cos(math.radians(LAT0))
DLAT = 0.5 / KM_PER_DEG_LAT  # ~0.00452 deg (half of 1km)
DLON = 0.5 / KM_PER_DEG_LON  # ~0.00461 deg (half of 1km)


def find_ml_root() -> Path:
    """Locate the ml directory across different runtime environments."""
    candidates = [
        Path(os.environ.get("ML_DIR", "")),
        Path(__file__).resolve().parents[3] / "ml",
        Path.cwd() / "ml",
        Path.cwd().parent / "ml",
        Path("/app/ml"),
    ]
    for candidate in candidates:
        if candidate and candidate.is_dir() and (candidate / "data").exists():
            return candidate.resolve()
    # Default fallback to relative path
    return (Path(__file__).resolve().parents[3] / "ml").resolve()


class MLService:
    _instance: MLService | None = None

    def __init__(self) -> None:
        self.root = find_ml_root()
        self.metrics_path = self.root / "outputs" / "metrics.json"
        self.scores_path = self.root / "outputs" / "cell_risk_scores.csv"
        self.grid_path = self.root / "data" / "processed" / "grid_cells.csv"
        self.model_path = self.root / "models" / "flood_model.joblib"

        self._grid_df: pd.DataFrame | None = None
        self._scores_df: pd.DataFrame | None = None
        self._metrics_cache: dict[str, Any] | None = None
        self._predictor: Any | None = None
        self._model_loaded: bool = False

    @classmethod
    def get_instance(cls) -> MLService:
        if cls._instance is None:
            cls._instance = MLService()
        return cls._instance

    @property
    def grid_df(self) -> pd.DataFrame:
        if self._grid_df is None:
            if self.grid_path.is_file():
                self._grid_df = pd.read_csv(self.grid_path)
            else:
                self._grid_df = pd.DataFrame()
        return self._grid_df

    @property
    def scores_df(self) -> pd.DataFrame:
        if self._scores_df is None:
            if self.scores_path.is_file():
                self._scores_df = pd.read_csv(self.scores_path)
            else:
                self._scores_df = pd.DataFrame()
        return self._scores_df

    def get_metrics(self) -> dict[str, Any]:
        if self._metrics_cache is None:
            if self.metrics_path.is_file():
                with open(self.metrics_path, "r", encoding="utf-8") as f:
                    self._metrics_cache = json.load(f)
            else:
                self._metrics_cache = {}
        return self._metrics_cache

    def get_predictor(self) -> Any | None:
        if self._predictor is None and self.model_path.is_file():
            try:
                import sys
                src_path = str(self.root / "src")
                if src_path not in sys.path:
                    sys.path.insert(0, src_path)
                from predict import FloodPredictor
                self._predictor = FloodPredictor()
                self._model_loaded = True
            except Exception as e:
                logger.warning(f"Could not load live FloodPredictor ({e}). Using tabular fallback.")
                self._predictor = None
        return self._predictor

    def get_nearest_cell(self, lat: float, lon: float) -> pd.Series | None:
        grid = self.grid_df
        if grid.empty:
            return None
        if not hasattr(self, "_grid_coords"):
            self._grid_coords = np.column_stack((grid["lat"].to_numpy(), grid["lon"].to_numpy()))
        dists = (self._grid_coords[:, 0] - lat) ** 2 + (self._grid_coords[:, 1] - lon) ** 2
        idx = int(np.argmin(dists))
        return grid.iloc[idx]

    def predict_location(
        self,
        lat: float,
        lon: float,
        rain_24h_mm: float = 100.0,
        drain_capacity_boost_pct: float = 0.0,
        desilting: bool = False,
        green_cover_increase: float = 0.0,
        fix_choke_points: bool = False,
        clear_encroachment: bool = False,
    ) -> dict[str, Any]:
        """Predict flood susceptibility score and details for any coordinates."""
        nearest = self.get_nearest_cell(lat, lon)
        if nearest is None:
            return {
                "lat": lat,
                "lon": lon,
                "risk_score": 0.0,
                "risk_label": "low",
                "flood_predicted": 0,
                "severity_class": 0,
                "confidence_score": 1.0,
                "nearest_cell_id": None,
                "zone": None,
                "contributing_factors": {},
            }

        cell_id = nearest["cell_id"]
        zone = str(nearest.get("zone", "Central"))

        # Try live model first
        predictor = self.get_predictor()
        if predictor is not None:
            try:
                res = predictor.scenario(
                    rain_24h_mm=rain_24h_mm,
                    drain_capacity_boost_pct=drain_capacity_boost_pct,
                    desilting=desilting,
                    green_cover_increase=green_cover_increase,
                    fix_choke_points=fix_choke_points,
                    clear_encroachment=clear_encroachment,
                    cells=[cell_id],
                )
                if not res.empty:
                    row = res.iloc[0]
                    prob = float(row["flood_probability"])
                    flooded = int(row["flood_predicted"])
                    severity = int(row["severity_class"])
                    conf = float(row["confidence_score"])

                    # Ensure physical monotonicity: mitigation interventions cannot increase risk above baseline
                    has_intervention = (
                        drain_capacity_boost_pct > 0
                        or desilting
                        or green_cover_increase > 0
                        or fix_choke_points
                        or clear_encroachment
                    )
                    if has_intervention:
                        base_res = predictor.scenario(rain_24h_mm=rain_24h_mm, cells=[cell_id])
                        if not base_res.empty:
                            base_row = base_res.iloc[0]
                            base_prob = float(base_row["flood_probability"])
                            if prob > base_prob:
                                prob = base_prob
                                flooded = int(base_row["flood_predicted"])
                                severity = min(severity, int(base_row["severity_class"]))

                    return {
                        "lat": lat,
                        "lon": lon,
                        "risk_score": prob,
                        "risk_label": self.score_to_label(prob),
                        "flood_predicted": flooded,
                        "severity_class": severity,
                        "confidence_score": conf,
                        "nearest_cell_id": cell_id,
                        "zone": zone,
                        "contributing_factors": self._extract_factors(nearest, rain_24h_mm),
                    }
            except Exception as e:
                logger.debug(f"Predictor scenario error: {e}")

        # Tabular fallback from cell_risk_scores.csv
        scores = self.scores_df
        risk_score = 0.0
        flooded = 0
        severity = 0
        conf = 0.85
        if not scores.empty and "cell_id" in scores.columns:
            # Snap rain to nearest scenario (50, 100, 150, 200)
            target_rain = min([50, 100, 150, 200], key=lambda x: abs(x - rain_24h_mm))
            matched = scores[(scores["cell_id"] == cell_id) & (scores["scenario_rain_24h_mm"] == target_rain)]
            if matched.empty:
                matched = scores[scores["cell_id"] == cell_id]
            if not matched.empty:
                r = matched.iloc[0]
                risk_score = float(r.get("flood_probability", 0.0))
                flooded = int(r.get("flood_predicted", 0))
                severity = int(r.get("severity_class", 0))
                conf = float(r.get("confidence_score", 0.85))

        # Apply intervention modifiers if supplied (tabular fallback path)
        if drain_capacity_boost_pct > 0 or desilting or green_cover_increase > 0 or fix_choke_points or clear_encroachment:
            reduction = (
                (drain_capacity_boost_pct * 0.003)
                + (0.05 if desilting else 0.0)
                + (green_cover_increase * 0.1)
                + (0.04 if fix_choke_points else 0.0)
                + (0.03 if clear_encroachment else 0.0)
            )
            risk_score = max(0.0, round(risk_score - reduction, 4))
            if risk_score < 0.265:
                flooded = 0
                severity = max(0, severity - 1)

        return {
            "lat": lat,
            "lon": lon,
            "risk_score": round(risk_score, 4),
            "risk_label": self.score_to_label(risk_score),
            "flood_predicted": flooded,
            "severity_class": severity,
            "confidence_score": round(conf, 3),
            "nearest_cell_id": cell_id,
            "zone": zone,
            "contributing_factors": self._extract_factors(nearest, rain_24h_mm),
        }

    def _extract_factors(self, cell: pd.Series, rain_mm: float) -> dict[str, float]:
        """Compute relative contributing drivers for susceptibility at this cell."""
        factors: dict[str, float] = {}
        excess = (rain_mm * 0.4) - float(cell.get("drain_capacity_mm_hr", 40.0)) * (1.0 - 0.45 * float(cell.get("drain_silt_index", 0.3)))
        factors["excess_over_drain_capacity_mm"] = round(float(max(0.0, excess)), 2)
        factors["low_lying_depth_m"] = round(float(cell.get("low_lying_m", 0.0)), 2)
        factors["dist_known_hotspot_km"] = round(float(cell.get("dist_known_hotspot_km", 5.0)), 2)
        factors["dist_primary_drain_km"] = round(float(cell.get("dist_primary_drain_km", 2.0)), 2)
        factors["dist_lake_km"] = round(float(cell.get("dist_lake_km", 3.0)), 2)
        factors["impervious_fraction"] = round(float(cell.get("impervious_frac", 0.6)), 2)
        factors["elevation_m"] = round(float(cell.get("elevation_m", 900.0)), 1)
        return factors

    @staticmethod
    def score_to_label(score: float) -> str:
        if score < 0.15:
            return "low"
        elif score < 0.35:
            return "medium"
        elif score < 0.60:
            return "high"
        return "very_high"

    def get_susceptibility_geojson(
        self,
        rain_mm: float = 100.0,
        bbox: tuple[float, float, float, float] | None = None,
    ) -> dict[str, Any]:
        """Generate GeoJSON FeatureCollection of 1km grid cells with risk scores."""
        predictor = self.get_predictor()
        if predictor is not None:
            try:
                scenario_df = predictor.scenario(rain_24h_mm=rain_mm)
            except Exception:
                scenario_df = self._fallback_scenario_df(rain_mm)
        else:
            scenario_df = self._fallback_scenario_df(rain_mm)

        if bbox is not None:
            lat_min, lon_min, lat_max, lon_max = bbox
            scenario_df = scenario_df[
                (scenario_df["lat"] >= lat_min)
                & (scenario_df["lat"] <= lat_max)
                & (scenario_df["lon"] >= lon_min)
                & (scenario_df["lon"] <= lon_max)
            ]

        features = []
        for _, row in scenario_df.iterrows():
            lat = float(row["lat"])
            lon = float(row["lon"])
            score = float(row.get("flood_probability", 0.0))
            flooded = int(row.get("flood_predicted", 0))
            severity = int(row.get("severity_class", 0))
            conf = float(row.get("confidence_score", 0.85))
            zone = str(row.get("zone", "Central"))
            pop = float(row.get("pop_density_per_km2", 0.0))
            people = float(row.get("people_at_risk", pop * score))
            hosp_dist = float(row.get("dist_hospital_km", 0.0))
            cell_id = str(row["cell_id"])

            polygon_coords = [
                [round(lon - DLON, 6), round(lat - DLAT, 6)],
                [round(lon + DLON, 6), round(lat - DLAT, 6)],
                [round(lon + DLON, 6), round(lat + DLAT, 6)],
                [round(lon - DLON, 6), round(lat + DLAT, 6)],
                [round(lon - DLON, 6), round(lat - DLAT, 6)],
            ]

            features.append(
                {
                    "type": "Feature",
                    "id": cell_id,
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [polygon_coords],
                    },
                    "properties": {
                        "cell_id": cell_id,
                        "zone": zone,
                        "risk_score": round(score, 4),
                        "risk_label": self.score_to_label(score),
                        "flood_predicted": flooded,
                        "severity_class": severity,
                        "confidence_score": round(conf, 3),
                        "pop_density_per_km2": round(pop, 1),
                        "people_at_risk": round(people, 0),
                        "dist_hospital_km": round(hosp_dist, 2),
                    },
                }
            )

        return {
            "type": "FeatureCollection",
            "features": features,
        }

    def _fallback_scenario_df(self, rain_mm: float) -> pd.DataFrame:
        scores = self.scores_df
        if scores.empty:
            grid = self.grid_df
            if grid.empty:
                return pd.DataFrame()
            df = grid[["cell_id", "lat", "lon", "zone", "pop_density_per_km2", "dist_hospital_km"]].copy()
            df["flood_probability"] = 0.05
            df["flood_predicted"] = 0
            df["severity_class"] = 0
            df["confidence_score"] = 0.8
            df["people_at_risk"] = 0.0
            return df

        target_rain = min([50, 100, 150, 200], key=lambda x: abs(x - rain_mm))
        matched = scores[scores["scenario_rain_24h_mm"] == target_rain].copy()
        if matched.empty:
            matched = scores[scores["scenario_rain_24h_mm"] == 100].copy()
        if "people_at_risk" not in matched.columns:
            matched["people_at_risk"] = (matched["flood_probability"] * matched["pop_density_per_km2"]).round(0)
        return matched

    def run_what_if_scenario(
        self,
        rain_24h_mm: float = 100.0,
        peak_fraction: float = 0.4,
        antecedent_3day_mm: float = 30.0,
        month: int = 9,
        drain_capacity_boost_pct: float = 0.0,
        desilting: bool = False,
        green_cover_increase: float = 0.0,
        fix_choke_points: bool = False,
        clear_encroachment: bool = False,
        zone: str | None = None,
    ) -> dict[str, Any]:
        """Evaluate full what-if scenario with before/after comparison."""
        predictor = self.get_predictor()
        grid = self.grid_df
        cells = list(grid[grid["zone"] == zone]["cell_id"]) if zone and not grid.empty else None

        if predictor is not None:
            base_df = predictor.scenario(
                rain_24h_mm=rain_24h_mm,
                peak_fraction=peak_fraction,
                antecedent_3day_mm=antecedent_3day_mm,
                month=month,
                cells=cells,
            )
            sim_df = predictor.scenario(
                rain_24h_mm=rain_24h_mm,
                peak_fraction=peak_fraction,
                antecedent_3day_mm=antecedent_3day_mm,
                month=month,
                drain_capacity_boost_pct=drain_capacity_boost_pct,
                desilting=desilting,
                green_cover_increase=green_cover_increase,
                fix_choke_points=fix_choke_points,
                clear_encroachment=clear_encroachment,
                cells=cells,
            )
        else:
            base_df = self._fallback_scenario_df(rain_24h_mm)
            if cells:
                base_df = base_df[base_df["cell_id"].isin(cells)]
            sim_df = base_df.copy()
            if drain_capacity_boost_pct > 0 or desilting or green_cover_increase > 0 or fix_choke_points or clear_encroachment:
                reduction = (
                    (drain_capacity_boost_pct * 0.003)
                    + (0.05 if desilting else 0.0)
                    + (green_cover_increase * 0.1)
                    + (0.04 if fix_choke_points else 0.0)
                    + (0.03 if clear_encroachment else 0.0)
                )
                sim_df["flood_probability"] = (sim_df["flood_probability"] - reduction).clip(lower=0.0).round(4)
                sim_df["flood_predicted"] = (sim_df["flood_probability"] >= 0.265).astype(int)
                sim_df["people_at_risk"] = (sim_df["flood_probability"] * sim_df["pop_density_per_km2"]).round(0)

        # Zone summaries
        zone_records = []
        for z, group in sim_df.groupby("zone"):
            zone_records.append(
                {
                    "zone": str(z),
                    "mean_flood_prob": round(float(group["flood_probability"].mean()), 4),
                    "high_risk_cells": int((group["flood_probability"] >= 0.265).sum()),
                    "total_cells": len(group),
                    "people_at_risk": round(float(group["people_at_risk"].sum()), 0),
                }
            )
        zone_records.sort(key=lambda x: -x["mean_flood_prob"])

        top_cells = (
            sim_df.sort_values("flood_probability", ascending=False)
            .head(10)[["cell_id", "lat", "lon", "zone", "flood_probability", "severity_class", "people_at_risk"]]
            .to_dict(orient="records")
        )

        return {
            "rain_24h_mm": rain_24h_mm,
            "drain_capacity_boost_pct": drain_capacity_boost_pct,
            "desilting": desilting,
            "green_cover_increase": green_cover_increase,
            "total_cells": len(sim_df),
            "cells_flooded": int(sim_df["flood_predicted"].sum()),
            "baseline_cells_flooded": int(base_df["flood_predicted"].sum()),
            "total_people_at_risk": round(float(sim_df["people_at_risk"].sum()), 0),
            "baseline_people_at_risk": round(float(base_df["people_at_risk"].sum()), 0),
            "zone_summary": zone_records,
            "top_risk_cells": top_cells,
        }

    def score_road_edge(self, lat_mid: float, lon_mid: float, rain_mm: float = 100.0) -> float:
        """Assign a flood risk score in [0, 1] to a road segment from its spatial location."""
        if not hasattr(self, "_edge_cache"):
            self._edge_cache = {}
        cache_key = (round(lat_mid, 4), round(lon_mid, 4), int(rain_mm))
        if cache_key in self._edge_cache:
            return self._edge_cache[cache_key]

        cell = self.get_nearest_cell(lat_mid, lon_mid)
        if cell is None:
            return 0.05
        cell_id = cell["cell_id"]
        scores = self.scores_df
        val = 0.05
        if not scores.empty and "cell_id" in scores.columns:
            target_rain = min([50, 100, 150, 200], key=lambda x: abs(x - rain_mm))
            matched = scores[(scores["cell_id"] == cell_id) & (scores["scenario_rain_24h_mm"] == target_rain)]
            if not matched.empty:
                val = float(matched.iloc[0].get("flood_probability", 0.05))
        self._edge_cache[cache_key] = val
        return val


ml_service = MLService.get_instance()
