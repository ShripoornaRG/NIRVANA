"""GeoJSON, CSV, scenario, and summary report exports."""

from __future__ import annotations

import csv
import io
import json

from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.models import ScenarioResultRecord
from app.schemas.map_layers import GeoJSONFeatureCollection
from app.services.flood_simulation_service import FloodSimulationService
from app.services.map_service import MapService
from app.services.road_network_service import RoadNetworkService


class ReportsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def export_geojson(self, layer_id: str) -> StreamingResponse:
        layer: GeoJSONFeatureCollection = await MapService(self.db).get_layer(layer_id)
        content = layer.model_dump_json(exclude_none=True)
        return StreamingResponse(
            iter([content]),
            media_type="application/geo+json",
            headers={"Content-Disposition": f'attachment; filename="{layer_id}.geojson"'},
        )

    async def export_csv(self, dataset: str) -> StreamingResponse:
        if dataset == "susceptibility_cells":
            from app.services.ml_service import ml_service
            df = ml_service.scores_df
            output = io.StringIO(newline="")
            df.to_csv(output, index=False)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={'Content-Disposition': 'attachment; filename="cell_risk_scores.csv"'},
            )

        if dataset != "road_risk_scores":
            raise ValueError(f"Unsupported CSV dataset: {dataset}")
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(
            [
                "segment_id",
                "osm_id",
                "name",
                "road_class",
                "length_m",
                "travel_time_s",
                "flood_risk_score",
                "centrality_score",
            ]
        )
        service = RoadNetworkService(self.db)
        offset = 0
        while True:
            rows = await service.list_segments(limit=1000, offset=offset)
            for segment in rows:
                writer.writerow(
                    [
                        segment.id,
                        segment.osm_id or "",
                        segment.name or "",
                        segment.road_class or "",
                        segment.length_m,
                        segment.travel_time_s,
                        "" if segment.flood_risk_score is None else segment.flood_risk_score,
                        "" if segment.centrality_score is None else segment.centrality_score,
                    ]
                )
            offset += len(rows)
            if len(rows) < 1000:
                break

        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={'Content-Disposition': 'attachment; filename="road_risk_scores.csv"'},
        )

    async def export_scenario(self, scenario_id: str) -> StreamingResponse:
        record = await self.db.get(ScenarioResultRecord, scenario_id)
        if record is None:
            raise LookupError(f"No saved simulation result exists for scenario '{scenario_id}'.")
        content = json.dumps(record.results, ensure_ascii=False)
        return StreamingResponse(
            iter([content]),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="scenario_{scenario_id}.json"'
            },
        )

    async def export_summary(self) -> StreamingResponse:
        graph_summary = await RoadNetworkService(self.db).get_graph_summary()
        scenarios = await FloodSimulationService(self.db).compare_predefined_scenarios()
        report = {
            "study_area_bbox": list(settings.bbox_tuple),
            "road_network": graph_summary.model_dump(mode="json"),
            "scenarios": [scenario.model_dump(mode="json") for scenario in scenarios],
            "data_sources": [
                {
                    "dataset": "Road network",
                    "source": "OpenStreetMap contributors",
                    "license": "ODbL-1.0",
                },
                {
                    "dataset": "Imported flood, drain, water, facility, elevation, and land-use layers",
                    "source": "Per-feature source metadata supplied at import time",
                    "license": "Per-feature license metadata supplied at import time",
                },
            ],
            "assumptions": [
                "Disruption scenarios are hypothetical and are not confirmed live closures.",
                "Predefined scenarios disrupt the highest-risk fraction of edges with supplied risk scores; no edges are selected when risk scores are absent.",
                "Hospital accessibility is null when no hospital location data is available.",
                "Simulation origins are an even sample of road-graph nodes, not a population-weighted census.",
                "Intervention coverage does not claim physical flood reduction without validated hydraulic effects.",
            ],
        }
        return StreamingResponse(
            iter([json.dumps(report, ensure_ascii=False)]),
            media_type="application/json",
            headers={'Content-Disposition': 'attachment; filename="flood_resilience_summary.json"'},
        )

    async def export_thresholds(self, fmt: str = "geojson") -> StreamingResponse:
        from app.services.threshold_service import threshold_service

        layer = threshold_service.compute_thresholds()
        if fmt.lower() == "csv":
            output = io.StringIO(newline="")
            rows = [f["properties"] for f in layer.features]
            if rows:
                writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={'Content-Disposition': 'attachment; filename="rainfall_thresholds.csv"'},
            )
        return StreamingResponse(
            iter([layer.model_dump_json()]),
            media_type="application/geo+json",
            headers={'Content-Disposition': 'attachment; filename="rainfall_thresholds.geojson"'},
        )

    async def export_drain_priority(self, top_n: int = 500) -> StreamingResponse:
        from app.services.risk_analysis_service import risk_analysis_service

        res = risk_analysis_service.drain_priority_list(top_n=top_n)
        output = io.StringIO(newline="")
        rows = [s.model_dump() for s in res.segments]
        if rows:
            writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={'Content-Disposition': 'attachment; filename="drain_priority.csv"'},
        )

    async def export_equity(self, rain_mm: float = 100.0) -> StreamingResponse:
        from app.services.risk_analysis_service import risk_analysis_service

        res = risk_analysis_service.equity_vulnerability_index(rain_mm=rain_mm)
        output = io.StringIO(newline="")
        rows = [c.model_dump() for c in res.top_vulnerable_cells]
        if rows:
            writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={'Content-Disposition': 'attachment; filename="equity_vulnerability.csv"'},
        )
