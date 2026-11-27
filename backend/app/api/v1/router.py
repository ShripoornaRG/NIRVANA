"""
Main API v1 router.
Each domain (map layers, road network, flood simulation, …) is mounted
as a sub-router so they stay independently testable and maintainable.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    map_layers,
    road_network,
    flood_simulation,
    accessibility,
    susceptibility,
    optimization,
    reports,
    geospatial,
    drainage,
    thresholds,
    risk_analysis,
    live_rainfall,
)

api_router = APIRouter()

api_router.include_router(
    map_layers.router,
    prefix="/map",
    tags=["Map Layers"],
)

api_router.include_router(
    road_network.router,
    prefix="/network",
    tags=["Road Network"],
)

api_router.include_router(
    flood_simulation.router,
    prefix="/simulation",
    tags=["Flood Simulation"],
)

api_router.include_router(
    accessibility.router,
    prefix="/accessibility",
    tags=["Accessibility"],
)

api_router.include_router(
    susceptibility.router,
    prefix="/susceptibility",
    tags=["Susceptibility"],
)

api_router.include_router(
    optimization.router,
    prefix="/optimization",
    tags=["Optimization"],
)

api_router.include_router(
    reports.router,
    prefix="/reports",
    tags=["Reports & Export"],
)

api_router.include_router(
    geospatial.router,
    prefix="/geospatial",
    tags=["Geospatial Analysis"],
)

api_router.include_router(
    drainage.router,
    prefix="/drainage",
    tags=["Drainage Network"],
)

api_router.include_router(
    thresholds.router,
    prefix="/threshold",
    tags=["Thresholds & Capacity"],
)

api_router.include_router(
    risk_analysis.router,
    prefix="/risk",
    tags=["Risk Analysis"],
)

api_router.include_router(
    live_rainfall.router,
    prefix="/live",
    tags=["Live Rainfall & Alerts"],
)
