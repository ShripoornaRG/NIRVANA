"""Feature engineering shared by training and prediction (Step 2: Feature Engineering)."""
import numpy as np
import pandas as pd

LAND_USES = ["Commercial", "Residential", "Peri-urban", "IT Park", "Industrial", "Green/Open"]

# Drainage-network features (from the drainage dataset, src/drainage_data.py)
DRAINAGE = [
    "dist_primary_drain_km", "dist_any_drain_km", "drain_len_primary_km", "drain_len_secondary_km",
    "drain_len_tertiary_km", "drain_density_km_per_km2", "drain_capacity_mm_hr", "drain_silt_index",
    "drain_lined_frac", "drain_encroached_frac", "years_since_desilting", "culvert_choke_points",
    "primary_load_index",
]
STATIC = [
    "elevation_m", "slope_pct", "low_lying_m", "dist_lake_km", "nearest_lake_area_ha",
    "lakes_within_2km", "lake_area_within_3km_ha", "lake_encroachment_index", "impervious_frac",
    "green_cover_frac", "pop_density_per_km2", "road_density_km_per_km2",
]
HISTORICAL = ["dist_known_hotspot_km", "hist_flood_count_2015_24"]
DYNAMIC = ["rain_24h_mm", "peak_hourly_mm", "antecedent_3day_mm", "month"]
DERIVED = ["excess_over_drain_mm_hr", "runoff_index", "lake_overflow_index", "monsoon_peak"]
DRAINAGE_DERIVED = ["drain_backflow_index", "choke_heavy_rain"]


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # how much the peak-hour rain exceeds what the drains can carry (silt reduces capacity)
    df["excess_over_drain_mm_hr"] = (df.peak_hourly_mm * (0.35 + 0.65 * df.impervious_frac)
                                     - df.drain_capacity_mm_hr * (1 - 0.45 * df.drain_silt_index))
    df["runoff_index"] = df.rain_24h_mm * df.impervious_frac + 0.3 * df.antecedent_3day_mm * df.impervious_frac
    df["lake_overflow_index"] = (np.clip(df.rain_24h_mm - 60, 0, None) * np.log1p(df.nearest_lake_area_ha)
                                 * np.exp(-df.dist_lake_km))
    df["monsoon_peak"] = df.month.isin([8, 9, 10]).astype(int)
    # drainage network under load: heavy rain on an overloaded primary drain / at choke points
    heavy = 1 / (1 + np.exp(-(df.rain_24h_mm - 80) / 12))
    df["drain_backflow_index"] = np.clip(df.primary_load_index - 1, 0, 3) * heavy
    df["choke_heavy_rain"] = np.minimum(df.culvert_choke_points, 3) * heavy
    for lu in LAND_USES:
        df[f"lu_{lu}"] = (df.land_use == lu).astype(int)
    return df


def feature_columns(include_history=True, include_drainage=True):
    cols = STATIC + DYNAMIC + DERIVED + [f"lu_{lu}" for lu in LAND_USES]
    if include_drainage:
        cols = cols + DRAINAGE + DRAINAGE_DERIVED
    else:   # baseline for comparison: no drainage information at all
        cols = [c for c in cols if c != "excess_over_drain_mm_hr"]
    return cols + HISTORICAL if include_history else cols
