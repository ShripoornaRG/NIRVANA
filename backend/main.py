"""
Bengaluru Flood Resilience & Mobility Decision Support System
FastAPI application entry-point.
"""

import sys
from pathlib import Path

# Ensure backend directory is in sys.path so 'app' can always be imported
backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.api.v1.router import api_router
from app.services.ml_service import ml_service

# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "GIS- and AI-powered platform for urban flood susceptibility, "
            "road-network disruption simulation, emergency-service accessibility "
            "analysis, and infrastructure optimisation for Bengaluru."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # ── Compression & CORS ────────────────────────────────────────────────────
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(api_router, prefix="/api/v1")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok", "version": settings.APP_VERSION}

    @app.get("/health/ready", tags=["health"])
    async def health_ready() -> dict:
        ml_loaded = ml_service.get_predictor() is not None
        grid_rows = len(ml_service.grid_df)
        db_status = "ok"
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception:
            db_status = "unavailable"

        return {
            "status": "ready" if (ml_loaded and grid_rows > 0) else "degraded",
            "version": settings.APP_VERSION,
            "ml_model_loaded": ml_loaded,
            "grid_cells": grid_rows,
            "database": db_status,
        }

    return app


app = create_app()
