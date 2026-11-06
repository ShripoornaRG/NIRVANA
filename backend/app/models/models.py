"""
SQLAlchemy ORM models for all PostGIS-backed tables.

All geometry columns use EPSG:4326 (WGS 84).
Run `alembic upgrade head` to apply migrations.
"""

from __future__ import annotations

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    BigInteger,
    Column,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)

from app.core.database import Base


# ---------------------------------------------------------------------------
# Flood locations  (Section 4.1)
# ---------------------------------------------------------------------------


class FloodLocation(Base):
    """Historically reported flood-prone point locations."""

    __tablename__ = "flood_locations"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(255), nullable=True)   # Dataset source name
    license = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    year_reported = Column(Integer, nullable=True)
    geom = Column(Geometry("POINT", srid=4326), nullable=False)


# ---------------------------------------------------------------------------
# Stormwater drains  (Section 4.2)
# ---------------------------------------------------------------------------


class StormwaterDrain(Base):
    """BBMP stormwater drain network."""

    __tablename__ = "stormwater_drains"

    id = Column(Integer, primary_key=True, index=True)
    drain_id = Column(String(100), nullable=True)
    drain_type = Column(String(100), nullable=True)   # primary / secondary / tertiary
    source = Column(String(255), nullable=True)
    license = Column(String(100), nullable=True)
    geom = Column(Geometry("MULTILINESTRING", srid=4326), nullable=False)


# ---------------------------------------------------------------------------
# Water bodies  (Section 4.1)
# ---------------------------------------------------------------------------


class WaterBody(Base):
    """Lakes, tanks and other water bodies."""

    __tablename__ = "water_bodies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=True)
    water_type = Column(String(100), nullable=True)  # lake / tank / river / wetland
    source = Column(String(255), nullable=True)
    license = Column(String(100), nullable=True)
    geom = Column(Geometry("MULTIPOLYGON", srid=4326), nullable=False)


class ElevationZone(Base):
    """Elevation or low-lying terrain zone derived from a documented dataset."""

    __tablename__ = "elevation_zones"

    id = Column(Integer, primary_key=True, index=True)
    elevation_class = Column(String(100), nullable=True)
    elevation_m = Column(Float, nullable=True)
    source = Column(String(255), nullable=True)
    license = Column(String(100), nullable=True)
    geom = Column(Geometry("MULTIPOLYGON", srid=4326), nullable=False)


class LandUse(Base):
    """Land-use / land-cover polygon from a validated source dataset."""

    __tablename__ = "land_use"

    id = Column(Integer, primary_key=True, index=True)
    land_class = Column(String(100), nullable=True)
    source = Column(String(255), nullable=True)
    license = Column(String(100), nullable=True)
    geom = Column(Geometry("MULTIPOLYGON", srid=4326), nullable=False)


# ---------------------------------------------------------------------------
# Essential facilities  (Section 4.6)
# ---------------------------------------------------------------------------


class Facility(Base):
    """Hospitals, clinics, fire stations, emergency services."""

    __tablename__ = "facilities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    facility_type = Column(String(100), nullable=False)  # hospital / clinic / fire_station / police
    address = Column(Text, nullable=True)
    osm_id = Column(String(100), nullable=True)
    source = Column(String(255), nullable=True)
    license = Column(String(100), nullable=True)
    geom = Column(Geometry("POINT", srid=4326), nullable=False)


# ---------------------------------------------------------------------------
# Road segments  (Sections 4.4, 4.7)
# ---------------------------------------------------------------------------


class RoadSegment(Base):
    """
    Individual road segments from the OSMnx graph, enriched with
    flood-risk scores and network centrality metrics.
    """

    __tablename__ = "road_segments"

    id = Column(BigInteger, primary_key=True, index=True)
    osm_id = Column(String(100), nullable=True, index=True)
    name = Column(String(255), nullable=True)
    road_class = Column(String(100), nullable=True)    # OSM highway tag value
    source = Column(String(255), nullable=True)
    license = Column(String(100), nullable=True)
    length_m = Column(Float, nullable=False)
    travel_time_s = Column(Float, nullable=False)
    flood_risk_score = Column(Float, nullable=True)    # [0, 1]  from susceptibility model
    centrality_score = Column(Float, nullable=True)    # betweenness centrality
    composite_score = Column(Float, nullable=True)     # combined critical-road score
    geom = Column(Geometry("LINESTRING", srid=4326), nullable=False)


# ---------------------------------------------------------------------------
# Susceptibility grid  (Section 4.3)
# ---------------------------------------------------------------------------


class SusceptibilityCell(Base):
    """Regular grid cells with ML-predicted flood susceptibility scores."""

    __tablename__ = "susceptibility_grid"

    id = Column(Integer, primary_key=True, index=True)
    risk_score = Column(Float, nullable=False)  # [0, 1]
    risk_label = Column(String(20), nullable=True)  # low / medium / high / very_high
    geom = Column(Geometry("POLYGON", srid=4326), nullable=False)


# ---------------------------------------------------------------------------
# Infrastructure interventions  (Section 4.8)
# ---------------------------------------------------------------------------


class Intervention(Base):
    """Candidate infrastructure interventions for optimization."""

    __tablename__ = "interventions"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    estimated_cost_inr = Column(Float, nullable=False)
    expected_benefit = Column(Text, nullable=True)
    target_segment_ids = Column(JSON, nullable=False, default=list)
    geom = Column(Geometry("POINT", srid=4326), nullable=True)  # intervention location


class ScenarioResultRecord(Base):
    """Most recent reproducible simulation output for each scenario ID."""

    __tablename__ = "scenario_results"

    scenario_id = Column(String(50), primary_key=True)
    results = Column(JSON, nullable=False)
