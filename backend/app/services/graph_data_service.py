"""Join database road-risk outputs onto cached OSM graph edges."""

from __future__ import annotations

import time
from collections import defaultdict

import networkx as nx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.road_graph import segment_id_for
from app.models.models import RoadSegment

_db_offline_until: float = 0.0


async def enrich_graph(graph: nx.MultiDiGraph, db: AsyncSession) -> nx.MultiDiGraph:
    if getattr(db, "is_offline", False):
        return graph
    global _db_offline_until
    rows = []
    if time.time() >= _db_offline_until:
        try:
            statement = select(
                RoadSegment.id,
                RoadSegment.osm_id,
                RoadSegment.flood_risk_score,
                RoadSegment.centrality_score,
                RoadSegment.composite_score,
            ).where(
                (RoadSegment.flood_risk_score.is_not(None))
                | (RoadSegment.centrality_score.is_not(None))
                | (RoadSegment.composite_score.is_not(None))
            )
            rows = (await db.execute(statement)).all()
        except Exception:
            _db_offline_until = time.time() + 60.0
            rows = []
    segment_scores: dict[int, dict[str, float]] = {}
    scores: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for segment_id, osm_id, risk, centrality, composite in rows:
        segment_scores[segment_id] = {}
        for field, value in (
            ("flood_risk_score", risk),
            ("centrality_score", centrality),
            ("composite_score", composite),
        ):
            if value is not None:
                segment_scores[segment_id][field] = float(value)
        if osm_id is None:
            continue
        for field, value in (
            ("flood_risk_score", risk),
            ("centrality_score", centrality),
            ("composite_score", composite),
        ):
            if value is not None:
                for matched_osm_id in str(osm_id).split(","):
                    scores[matched_osm_id][field].append(float(value))

    enriched = graph.copy()
    for u, v, key, data in enriched.edges(keys=True, data=True):
        exact_score = segment_scores.get(segment_id_for(u, v, key, data), {})
        for field, value in exact_score.items():
            data[field] = value
        osmids = data.get("osmid")
        if not isinstance(osmids, (list, tuple, set)):
            osmids = [osmids]
        matched = [scores[str(osmid)] for osmid in osmids if osmid is not None and str(osmid) in scores]
        for field in ("flood_risk_score", "centrality_score", "composite_score"):
            values = [value for score in matched for value in score[field]]
            if values and field not in exact_score:
                data[field] = sum(values) / len(values)
        if data.get("flood_risk_score") is None and enriched.number_of_nodes() > 0:
            try:
                mid_x = (float(enriched.nodes[u]["x"]) + float(enriched.nodes[v]["x"])) / 2.0
                mid_y = (float(enriched.nodes[u]["y"]) + float(enriched.nodes[v]["y"])) / 2.0
                from app.services.ml_service import ml_service
                data["flood_risk_score"] = ml_service.score_road_edge(mid_y, mid_x)
            except Exception:
                pass
    return enriched
