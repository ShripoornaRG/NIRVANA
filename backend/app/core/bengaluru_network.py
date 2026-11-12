"""Baseline arterial road network for Bengaluru.

Used to provide immediate, fully functional road routing, centrality ranking,
and flood risk analysis even when an external OSM download is unavailable.
"""

from __future__ import annotations

import math
from typing import Any

import networkx as nx

from app.services.ml_service import ml_service

# Key junctions and hubs in Bengaluru (lat, lon)
BENGALURU_NODES: list[tuple[str, str, float, float]] = [
    ("1", "Majestic / City Railway", 12.9778, 77.5713),
    ("2", "Corporation / Hudson Circle", 12.9698, 77.5898),
    ("3", "MG Road / Brigade Road", 12.9756, 77.6066),
    ("4", "Indiranagar 100ft Rd", 12.9784, 77.6408),
    ("5", "Domlur Flyover / Inner Ring Rd", 12.9610, 77.6387),
    ("6", "Marathahalli Junction", 12.9562, 77.7011),
    ("7", "Whitefield / Hope Farm", 12.9840, 77.7510),
    ("8", "Bellandur / Ecospace ORR", 12.9260, 77.6760),
    ("9", "Silk Board Junction", 12.9172, 77.6229),
    ("10", "Electronic City Toll", 12.8452, 77.6602),
    ("11", "BTM Layout / Udupi Garden", 12.9166, 77.6101),
    ("12", "Jayadeva Flyover", 12.9180, 77.6000),
    ("13", "Dairy Circle / Bannerghatta Rd", 12.9385, 77.6015),
    ("14", "South End Circle / Jayanagar", 12.9360, 77.5790),
    ("15", "Lalbagh Main Gate", 12.9507, 77.5847),
    ("16", "KR Market / Town Hall", 12.9634, 77.5772),
    ("17", "Sirsi Circle / Mysore Rd Flyover", 12.9560, 77.5500),
    ("18", "Nayandahalli Junction", 12.9420, 77.5230),
    ("19", "Kengeri Bus Terminal", 12.9150, 77.4850),
    ("20", "Rajajinagar 1st Block", 12.9900, 77.5500),
    ("21", "Yeshwanthpur Circle", 13.0238, 77.5508),
    ("22", "Malleshwaram 8th Cross", 13.0031, 77.5702),
    ("23", "Mekhri Circle", 13.0098, 77.5840),
    ("24", "Hebbal Flyover", 13.0400, 77.5950),
    ("25", "Manyata / Nagavara Junction", 13.0450, 77.6200),
    ("26", "Hennur Cross", 13.0350, 77.6400),
    ("27", "Kalyan Nagar / HRBR Layout", 13.0220, 77.6450),
    ("28", "KR Puram Hanging Bridge", 13.0000, 77.6950),
    ("29", "Tin Factory", 12.9930, 77.6650),
    ("30", "Koramangala Sony World", 12.9352, 77.6245),
    ("31", "HSR Layout BDA Complex", 12.9116, 77.6389),
    ("32", "Agara Junction / Sarjapur Rd", 12.9220, 77.6420),
    ("33", "Rainbow Drive / Sarjapur Rd", 12.9100, 77.6830),
    ("34", "Kogilu Cross / Yelahanka", 13.1000, 77.6100),
    ("35", "Vidyaranyapura Main", 13.0800, 77.5600),
    ("36", "Banashankari Bus Station", 12.9155, 77.5736),
    ("37", "Yelachenahalli / Metro", 12.8950, 77.5700),
    ("38", "Konanakunte Cross", 12.8850, 77.5700),
    ("39", "Doddaballapur Road Junction", 13.1007, 77.5800),
    ("40", "Peenya Industrial Area", 13.0300, 77.5250),
]

# Major connecting arterial corridors: (node_u, node_v, name, highway, speed_kmh)
BENGALURU_EDGES: list[tuple[str, str, str, str, float]] = [
    # Outer Ring Road (ORR) Loop
    ("24", "25", "Outer Ring Road (Hebbal - Manyata)", "primary", 45),
    ("25", "26", "Outer Ring Road (Manyata - Hennur)", "primary", 45),
    ("26", "27", "Outer Ring Road (Hennur - HRBR)", "primary", 45),
    ("27", "28", "Outer Ring Road (HRBR - KR Puram)", "primary", 45),
    ("28", "6", "Outer Ring Road (KR Puram - Marathahalli)", "trunk", 50),
    ("6", "8", "Outer Ring Road (Marathahalli - Bellandur Ecospace)", "trunk", 45),
    ("8", "32", "Outer Ring Road (Bellandur - Agara)", "trunk", 45),
    ("32", "9", "Outer Ring Road (Agara - Silk Board)", "trunk", 40),
    ("9", "11", "Outer Ring Road (Silk Board - BTM)", "primary", 40),
    ("11", "12", "Outer Ring Road (BTM - Jayadeva)", "primary", 40),
    ("12", "36", "Outer Ring Road (Jayadeva - Banashankari)", "primary", 45),
    ("36", "18", "Outer Ring Road (Banashankari - Nayandahalli)", "primary", 45),
    ("18", "20", "Ring Road (Nayandahalli - Rajajinagar)", "primary", 40),
    ("20", "21", "Chord Road (Rajajinagar - Yeshwanthpur)", "primary", 40),
    ("21", "23", "CV Raman Road (Yeshwanthpur - Mekhri Circle)", "primary", 45),
    ("23", "24", "Bellary Road (Mekhri Circle - Hebbal)", "trunk", 60),

    # Radials & Core
    ("1", "2", "KGB Road (Majestic - Corporation)", "primary", 30),
    ("2", "3", "Kasturba / MG Road", "primary", 35),
    ("3", "4", "Old Madras Rd / CMH Rd (MG Rd - Indiranagar)", "primary", 35),
    ("4", "5", "100 Ft Road (Indiranagar - Domlur)", "secondary", 35),
    ("5", "30", "Inner Ring Road (Domlur - Koramangala)", "primary", 45),
    ("30", "9", "Koramangala 80ft Rd (Koramangala - Silk Board)", "primary", 35),
    ("5", "6", "Old Airport Road (Domlur - Marathahalli)", "primary", 40),
    ("6", "7", "Varthur Road (Marathahalli - Whitefield)", "primary", 40),
    ("28", "7", "ITPL Main Road (KR Puram - Whitefield)", "primary", 40),
    ("4", "29", "Old Madras Road (Indiranagar - Tin Factory)", "primary", 40),
    ("29", "28", "Old Madras Road (Tin Factory - KR Puram)", "trunk", 45),
    ("2", "29", "Old Madras Road Direct Radial", "primary", 40),

    # South Corridors
    ("9", "10", "Hosur Road Expressway (Silk Board - Electronic City)", "motorway", 70),
    ("9", "31", "HSR Link (Silk Board - HSR Layout)", "secondary", 35),
    ("31", "32", "27th Main (HSR - Agara)", "secondary", 35),
    ("32", "33", "Sarjapur Road (Agara - Rainbow Drive)", "primary", 35),
    ("33", "7", "Sarjapur-Whitefield Link", "secondary", 35),
    ("2", "15", "JC Road / Lalbagh", "primary", 30),
    ("15", "13", "Bannerghatta Road (Lalbagh - Dairy Circle)", "primary", 35),
    ("13", "12", "Bannerghatta Road (Dairy Circle - Jayadeva)", "primary", 35),
    ("15", "14", "Krumbiegal / RV Road", "primary", 35),
    ("14", "36", "Kanakapura Road (South End - Banashankari)", "primary", 40),
    ("36", "37", "Kanakapura Road (Banashankari - Yelachenahalli)", "primary", 40),
    ("37", "38", "Kanakapura Road (Yelachenahalli - Konanakunte)", "primary", 45),

    # West Corridors
    ("2", "16", "N R Road (Corporation - KR Market)", "primary", 25),
    ("16", "17", "Sirsi Circle Flyover (KR Market - Sirsi)", "primary", 45),
    ("17", "18", "Mysore Road (Sirsi - Nayandahalli)", "primary", 45),
    ("18", "19", "Mysuru Road (Nayandahalli - Kengeri)", "trunk", 55),
    ("1", "22", "Subedar Chatram Rd (Majestic - Malleshwaram)", "primary", 30),
    ("22", "21", "Margosa Rd (Malleshwaram - Yeshwanthpur)", "primary", 35),
    ("21", "40", "Tumakuru Road (Yeshwanthpur - Peenya)", "trunk", 55),
    ("21", "35", "BEL Road / Vidyaranyapura Link", "secondary", 35),
    ("1", "23", "Palace Road / Bellary Rd (Majestic - Mekhri)", "primary", 40),
    ("24", "34", "Bellary Road / Airport Expressway (Hebbal - Kogilu)", "trunk", 65),
    ("34", "39", "Airport Expressway (Kogilu - Doddaballapur Cross)", "trunk", 70),
]


def _haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two GPS points in meters."""
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 1)


_cached_bengaluru_graph: nx.MultiDiGraph | None = None

def create_default_bengaluru_graph() -> nx.MultiDiGraph:
    """Build and return the baseline Bengaluru arterial MultiDiGraph."""
    global _cached_bengaluru_graph
    if _cached_bengaluru_graph is not None:
        return _cached_bengaluru_graph.copy()

    graph = nx.MultiDiGraph()
    node_map: dict[str, tuple[float, float]] = {}

    for nid, name, lat, lon in BENGALURU_NODES:
        graph.add_node(nid, x=float(lon), y=float(lat), name=name)
        node_map[nid] = (lat, lon)

    for u, v, name, highway, speed_kmh in BENGALURU_EDGES:
        lat1, lon1 = node_map[u]
        lat2, lon2 = node_map[v]
        dist_m = _haversine_distance_m(lat1, lon1, lat2, lon2)
        speed_ms = speed_kmh * (1000.0 / 3600.0)
        travel_time_s = round(dist_m / speed_ms, 1)

        mid_lat = (lat1 + lat2) / 2.0
        mid_lon = (lon1 + lon2) / 2.0
        risk = ml_service.score_road_edge(mid_lat, mid_lon)

        osmid_fwd = int(f"99{u}{v}")
        osmid_rev = int(f"99{v}{u}")

        # Add bidirectional edges
        graph.add_edge(
            u,
            v,
            key=0,
            osmid=osmid_fwd,
            name=name,
            highway=highway,
            length=dist_m,
            travel_time=travel_time_s,
            flood_risk_score=risk,
        )
        graph.add_edge(
            v,
            u,
            key=0,
            osmid=osmid_rev,
            name=name,
            highway=highway,
            length=dist_m,
            travel_time=travel_time_s,
            flood_risk_score=risk,
        )

    _cached_bengaluru_graph = graph
    return graph.copy()
