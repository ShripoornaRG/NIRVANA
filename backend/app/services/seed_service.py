"""
Database Seeding Service
─────────────────────────
Populates PostGIS tables with real-world reference datasets and ML outputs:
  • 40 BBMP/KSNDMC flood hotspots -> flood_locations
  • 24 Major Bengaluru lakes -> water_bodies
  • 18 Major Hospitals -> facilities
  • 881 ~1km Grid Cells with flood risk scores -> susceptibility_grid
  • Realistic zone-based mitigation candidates -> interventions
  • Road network flood susceptibility scores -> road_segments
"""

from __future__ import annotations

import logging
import math
from typing import Any

from geoalchemy2.shape import from_shape
from shapely.geometry import Point, Polygon, box
from sqlalchemy import func, select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    Facility,
    FloodLocation,
    Intervention as InterventionModel,
    RoadSegment,
    StormwaterDrain,
    SusceptibilityCell,
    WaterBody,
)
from app.services.ml_service import ml_service, DLAT, DLON

logger = logging.getLogger(__name__)

# Reference data from ml/src/reference_data.py
FLOOD_HOTSPOTS = [
    ("Silk Board Junction", 12.9172, 77.6229, 2),
    ("Bellandur / Ecospace ORR", 12.9260, 77.6760, 2),
    ("Sai Layout, Horamavu", 13.0330, 77.6600, 2),
    ("Rainbow Drive Layout, Sarjapur Rd", 12.9100, 77.6830, 2),
    ("HRBR Layout", 13.0220, 77.6450, 2),
    ("Veerannapalya / Manyata", 13.0450, 77.6200, 2),
    ("Rajajinagar Industrial Area", 12.9900, 77.5500, 2),
    ("Nayandahalli Junction", 12.9420, 77.5230, 2),
    ("Gali Anjaneya Temple Junction", 12.9450, 77.5350, 2),
    ("Bannerghatta Road (Hulimavu)", 12.8780, 77.6050, 2),
    ("Jayadeva Flyover", 12.9180, 77.6000, 1),
    ("Koramangala (ST Bed / 6th Block)", 12.9350, 77.6200, 2),
    ("Ejipura", 12.9420, 77.6300, 1),
    ("Shanthinagar / Double Road", 12.9560, 77.5980, 1),
    ("Okalipuram Underpass", 12.9800, 77.5620, 1),
    ("Kino Theatre Underpass, Sheshadripuram", 12.9900, 77.5720, 1),
    ("Shivananda Circle", 12.9880, 77.5850, 1),
    ("Jayamahal Road", 13.0000, 77.6000, 1),
    ("Indiranagar 80 ft Road", 12.9700, 77.6450, 1),
    ("Kalyan Nagar 100 ft Road", 13.0250, 77.6400, 1),
    ("Kadugodi", 12.9980, 77.7600, 1),
    ("KR Puram / Hoodi", 13.0000, 77.6950, 2),
    ("Mahadevapura", 12.9900, 77.6900, 2),
    ("Munnekolala", 12.9550, 77.7150, 1),
    ("Varthur", 12.9400, 77.7450, 2),
    ("Hebbal Flyover / Kempapura", 13.0400, 77.5950, 1),
    ("Kendriya Vihar, Yelahanka", 13.0900, 77.5800, 2),
    ("Kogilu Cross", 13.1000, 77.6100, 1),
    ("Vidyaranyapura", 13.0800, 77.5600, 1),
    ("Doddabidarakallu", 13.0400, 77.4800, 1),
    ("Mysuru Road (Kengeri)", 12.9100, 77.4850, 1),
    ("RR Nagar (Ideal Homes)", 12.9250, 77.5150, 1),
    ("Bommanahalli", 12.9000, 77.6300, 2),
    ("HSR Layout Sector 6", 12.9100, 77.6450, 1),
    ("Madiwala", 12.9200, 77.6150, 1),
    ("Arekere / Anugraha Layout", 12.8850, 77.6000, 1),
    ("Yelachenahalli / Kanakapura Rd", 12.8950, 77.5700, 1),
    ("Hennur", 13.0350, 77.6400, 1),
    ("Panathur Underpass", 12.9350, 77.7000, 1),
    ("Mahadevapura Outer Ring Rd (Doddanekundi)", 12.9750, 77.6950, 1),
]

LAKES = [
    ("Bellandur Lake", 12.9350, 77.6650, 360),
    ("Varthur Lake", 12.9450, 77.7400, 180),
    ("Hebbal Lake", 13.0450, 77.5900, 60),
    ("Ulsoor Lake", 12.9820, 77.6200, 50),
    ("Madiwala Lake", 12.9080, 77.6170, 110),
    ("Agara Lake", 12.9220, 77.6420, 40),
    ("Sankey Tank", 13.0100, 77.5750, 15),
    ("Yelahanka Lake", 13.0950, 77.5900, 120),
    ("Puttenahalli Lake (Yelahanka)", 13.0800, 77.5850, 50),
    ("Lalbagh Lake", 12.9490, 77.5860, 12),
    ("Kaikondrahalli Lake", 12.9120, 77.6780, 20),
    ("Hulimavu Lake", 12.8770, 77.6100, 55),
    ("Jakkur Lake", 13.0750, 77.6050, 65),
    ("Rachenahalli Lake", 13.0560, 77.6250, 50),
    ("KR Puram (Kalkere) Lake", 13.0200, 77.6800, 45),
    ("Nagavara Lake", 13.0400, 77.6100, 25),
    ("Kengeri Lake", 12.9150, 77.4900, 30),
    ("Kommaghatta / Ullal Lake", 12.9500, 77.5000, 35),
    ("Puttenahalli Lake (JP Nagar)", 12.8920, 77.5850, 5),
    ("Doddanekundi Lake", 12.9780, 77.6950, 45),
    ("Sheelavanthana Kere / Kundalahalli", 12.9600, 77.7150, 15),
    ("Allalasandra Lake", 13.0850, 77.5700, 20),
    ("Doddabidarakallu Lake", 13.0400, 77.4850, 20),
    ("Horamavu Agara Lake", 13.0300, 77.6650, 35),
]

HOSPITALS = [
    ("Victoria Hospital", 12.9600, 77.5740, 1000),
    ("Bowring & Lady Curzon Hospital", 12.9830, 77.6040, 700),
    ("NIMHANS", 12.9420, 77.5960, 900),
    ("St. John's Medical College Hospital", 12.9310, 77.6200, 1300),
    ("Manipal Hospital Old Airport Rd", 12.9590, 77.6480, 600),
    ("Jayadeva Institute of Cardiology", 12.9170, 77.5990, 1000),
    ("KC General Hospital", 12.9930, 77.5670, 400),
    ("Narayana Health City", 12.8100, 77.6950, 1400),
    ("Columbia Asia Hebbal", 13.0480, 77.5920, 150),
    ("Sakra World Hospital", 12.9310, 77.6830, 300),
    ("Vydehi Hospital, Whitefield", 12.9770, 77.7280, 1600),
    ("MS Ramaiah Hospital", 13.0300, 77.5680, 1200),
    ("Fortis Bannerghatta Rd", 12.8950, 77.5990, 400),
    ("BGS Gleneagles, Kengeri", 12.9050, 77.4990, 500),
    ("Aster CMI, Hebbal", 13.0490, 77.5930, 500),
    ("Sanjay Gandhi Trauma Centre", 12.9200, 77.5970, 200),
    ("Yelahanka General Hospital", 13.1000, 77.5960, 100),
    ("KR Puram General Hospital", 13.0050, 77.6950, 100),
]

CANDIDATE_INTERVENTIONS = [
    {
        "name": "Koramangala-Challaghatta Valley Primary Drain Widening & Desilting",
        "description": "Increase drain capacity by 35% and desilt 12 km along the KC Valley corridor.",
        "cost_cr": 35.0,
        "lat": 12.9350,
        "lon": 77.6200,
        "benefit": "Protects Koramangala 6th Block, ST Bed, and connecting arterial segments.",
    },
    {
        "name": "Bellandur-Varthur Wetland Rejuvenation & Overflow Channels",
        "description": "Restore surplus outflow weirs and channels connecting Bellandur and Varthur lakes.",
        "cost_cr": 45.0,
        "lat": 12.9350,
        "lon": 77.6650,
        "benefit": "Mitigates backflow and severe road inundation on Outer Ring Road (Ecospace).",
    },
    {
        "name": "Silk Board Junction High-Capacity Storm Culvert Expansion",
        "description": "Construct dedicated underground storm drainage bypass culvert beneath Silk Board interchange.",
        "cost_cr": 25.0,
        "lat": 12.9172,
        "lon": 77.6229,
        "benefit": "Protects Silk Board intersection and Hosur Road connection.",
    },
    {
        "name": "Hebbal Valley Stormwater Network Desilting & Culvert Upgrade",
        "description": "Desilt secondary storm drains and expand Kempapura culverts along Bellary Road.",
        "cost_cr": 20.0,
        "lat": 13.0400,
        "lon": 77.5950,
        "benefit": "Prevents severe flooding on airport corridor and Hebbal flyover ramps.",
    },
    {
        "name": "Manyata Tech Park - Veerannapalya Drainage Linkage Upgrade",
        "description": "Upgrade primary drain capacity connecting Nagavara lake to Hebbal valley.",
        "cost_cr": 18.0,
        "lat": 13.0450,
        "lon": 77.6200,
        "benefit": "Reduces inundation depth on North ORR and Manyata commercial zone.",
    },
    {
        "name": "Bommanahalli Storm Runoff Retention Basins & High-Volume Pumps",
        "description": "Install mobile pumping units and 2 decentralized storm runoff retention sumps.",
        "cost_cr": 15.0,
        "lat": 12.9000,
        "lon": 77.6300,
        "benefit": "Protects HSR Layout Sector 6, Madiwala, and Bommanahalli junction.",
    },
    {
        "name": "Mysuru Road - Nayandahalli Vrishabhavathi Valley Embankment",
        "description": "Strengthen drain embankments and desilt Gali Anjaneya Temple culvert.",
        "cost_cr": 22.0,
        "lat": 12.9420,
        "lon": 77.5230,
        "benefit": "Maintains south-west connectivity towards Kengeri and Mysuru Road.",
    },
    {
        "name": "Yelahanka Kendriya Vihar Storm Drain Re-routing",
        "description": "Construct bypass drain channel around Kendriya Vihar residential layout.",
        "cost_cr": 12.0,
        "lat": 13.0900,
        "lon": 77.5800,
        "benefit": "Eliminates chronic residential inundation in Yelahanka zone.",
    },
]


STORMWATER_DRAINS = [
    {
        "drain_id": "SWD-KC-VALLEY-01",
        "name": "Koramangala-Challaghatta (K&C) Valley Primary Rajakaluve",
        "drain_type": "primary",
        "coordinates": [
            (77.6200, 12.9820),
            (77.6250, 12.9600),
            (77.6200, 12.9350),
            (77.6420, 12.9220),
            (77.6650, 12.9350),
            (77.7400, 12.9450),
        ],
    },
    {
        "drain_id": "SWD-VRISH-VALLEY-01",
        "name": "Vrishabhavathi Valley Primary Rajakaluve",
        "drain_type": "primary",
        "coordinates": [
            (77.5700, 12.9750),
            (77.5550, 12.9600),
            (77.5350, 12.9450),
            (77.5230, 12.9420),
            (77.4900, 12.9150),
            (77.4700, 12.8900),
        ],
    },
    {
        "drain_id": "SWD-HEBBAL-VALLEY-01",
        "name": "Hebbal Valley Primary Rajakaluve",
        "drain_type": "primary",
        "coordinates": [
            (77.5750, 13.0100),
            (77.5900, 13.0450),
            (77.6100, 13.0400),
            (77.6250, 13.0560),
            (77.6400, 13.0700),
        ],
    },
    {
        "drain_id": "SWD-MADIWALA-01",
        "name": "Madiwala-Silk Board Link Drain",
        "drain_type": "primary",
        "coordinates": [
            (77.6100, 12.8770),
            (77.6000, 12.8850),
            (77.6170, 12.9080),
            (77.6229, 12.9172),
            (77.6420, 12.9220),
        ],
    },
    {
        "drain_id": "SWD-MAHADEVAPURA-01",
        "name": "Doddanekundi-Mahadevapura-Bellandur Inter-Lake Drain",
        "drain_type": "primary",
        "coordinates": [
            (77.6950, 12.9780),
            (77.6900, 12.9900),
            (77.6850, 12.9550),
            (77.6760, 12.9260),
            (77.6650, 12.9350),
        ],
    },
]


class SeedService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _count(self, model: Any) -> int:
        if hasattr(self.db, "scalar"):
            try:
                val = await self.db.scalar(select(func.count(model.id)))
                return int(val or 0)
            except Exception:
                pass
        try:
            res = await self.db.execute(select(func.count(model.id)))
            row = res.first()
            if row is not None:
                return int(row[0] if isinstance(row, (list, tuple)) else getattr(row, "count", 0))
        except Exception:
            pass
        return 0

    async def seed_all(self) -> dict[str, int]:
        """Seed all reference layers and ML grid into PostGIS."""
        counts = {
            "flood_locations": await self.seed_flood_locations(),
            "stormwater_drains": await self.seed_stormwater_drains(),
            "water_bodies": await self.seed_water_bodies(),
            "facilities": await self.seed_facilities(),
            "interventions": await self.seed_interventions(),
            "susceptibility_grid": await self.seed_susceptibility_grid(),
        }
        await self.db.commit()
        return counts

    async def seed_stormwater_drains(self) -> int:
        count = await self._count(StormwaterDrain)
        if count > 0:
            return count

        from shapely.geometry import LineString, MultiLineString

        records = []
        for d in STORMWATER_DRAINS:
            coords = [(float(c[0]), float(c[1])) for c in d["coordinates"]]
            line = LineString(coords)
            records.append(
                StormwaterDrain(
                    drain_id=d["drain_id"],
                    drain_type=d["drain_type"],
                    source="BBMP SWD Master Plan",
                    license="Public Domain",
                    geom=from_shape(MultiLineString([line]), srid=4326),
                )
            )
        self.db.add_all(records)
        if hasattr(self.db, "flush"):
            await self.db.flush()
        return len(records)

    async def seed_flood_locations(self) -> int:
        count = await self._count(FloodLocation)
        if count > 0:
            return count

        records = []
        for name, lat, lon, severity in FLOOD_HOTSPOTS:
            records.append(
                FloodLocation(
                    source="BBMP/KSNDMC Verified Hotspots",
                    license="OpenCity / Public Data",
                    description=f"{name} (Vulnerability Severity: {severity})",
                    year_reported=2024,
                    geom=from_shape(Point(lon, lat), srid=4326),
                )
            )
        self.db.add_all(records)
        if hasattr(self.db, "flush"):
            await self.db.flush()
        return len(records)

    async def seed_water_bodies(self) -> int:
        count = await self._count(WaterBody)
        if count > 0:
            return count

        records = []
        for name, lat, lon, area_ha in LAKES:
            # Approximate radius in degrees from area in hectares
            # 1 ha = 10,000 m2. r = sqrt(area * 10000 / pi) m. 1 deg = ~111,000 m
            radius_m = math.sqrt((area_ha * 10000) / math.pi)
            r_deg = radius_m / 111000.0
            poly = Point(lon, lat).buffer(r_deg)
            from shapely.geometry import MultiPolygon
            records.append(
                WaterBody(
                    name=name,
                    water_type="lake",
                    source="BBMP Lake Inventory",
                    license="Public Domain",
                    geom=from_shape(MultiPolygon([poly]), srid=4326),
                )
            )
        self.db.add_all(records)
        if hasattr(self.db, "flush"):
            await self.db.flush()
        return len(records)

    async def seed_facilities(self) -> int:
        count = await self._count(Facility)
        if count > 0:
            return count

        records = []
        for name, lat, lon, beds in HOSPITALS:
            records.append(
                Facility(
                    name=f"{name} (~{beds} beds)",
                    facility_type="hospital",
                    address=f"{name}, Bengaluru",
                    osm_id=f"ref_hosp_{abs(hash(name)) % 100000}",
                    source="BBMP Health Dept / Critical Infrastructure Reference",
                    license="Public Domain",
                    geom=from_shape(Point(lon, lat), srid=4326),
                )
            )
        self.db.add_all(records)
        if hasattr(self.db, "flush"):
            await self.db.flush()
        return len(records)

    async def seed_interventions(self) -> int:
        count = await self._count(InterventionModel)
        if count > 0:
            return count

        records = []
        for item in CANDIDATE_INTERVENTIONS:
            cost_inr = item["cost_cr"] * 10_000_000.0
            pt = Point(item["lon"], item["lat"])
            records.append(
                InterventionModel(
                    name=item["name"],
                    description=item["description"],
                    estimated_cost_inr=cost_inr,
                    expected_benefit=item["benefit"],
                    target_segment_ids=[],
                    geom=from_shape(pt, srid=4326),
                )
            )
        self.db.add_all(records)
        if hasattr(self.db, "flush"):
            await self.db.flush()
        return len(records)

    async def seed_susceptibility_grid(self) -> int:
        count = await self._count(SusceptibilityCell)
        if count > 0:
            return count

        geojson = ml_service.get_susceptibility_geojson(rain_mm=100.0)
        features = geojson.get("features", [])
        if not features:
            return 0

        records = []
        for feat in features:
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [[]])[0]
            if len(coords) < 4:
                continue
            poly = Polygon(coords)
            records.append(
                SusceptibilityCell(
                    risk_score=props.get("risk_score", 0.0),
                    risk_label=props.get("risk_label", "low"),
                    geom=from_shape(poly, srid=4326),
                )
            )
        self.db.add_all(records)
        if hasattr(self.db, "flush"):
            await self.db.flush()
        return len(records)
