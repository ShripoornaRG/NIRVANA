"""
Application settings loaded from environment variables / .env file.
"""

from __future__ import annotations

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "Bengaluru Flood Resilience API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    DATA_ADMIN_API_KEY: str | None = None

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:password@localhost:5432/flood_resilience"
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # ── Study area (Bengaluru) ────────────────────────────────────────────────
    # Bounding box: (lat_min, lon_min, lat_max, lon_max)
    STUDY_AREA_BBOX: str = "12.834,77.460,13.139,77.750"

    # ── Cache ─────────────────────────────────────────────────────────────────
    CACHE_DIR: str = "./cache"

    @property
    def bbox_tuple(self) -> tuple[float, float, float, float]:
        """Return the study-area bbox as (lat_min, lon_min, lat_max, lon_max)."""
        parts = [float(v) for v in self.STUDY_AREA_BBOX.split(",")]
        return (parts[0], parts[1], parts[2], parts[3])


settings = Settings()
