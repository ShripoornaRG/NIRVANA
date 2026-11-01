"""
Reports Service
────────────────
Generates data exports (GeoJSON, CSV, JSON) as streaming responses.
"""

from __future__ import annotations

import csv
import io
import json

from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession


class ReportsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def export_geojson(self, layer_id: str) -> StreamingResponse:
        """
        TODO: Query the appropriate PostGIS table and stream GeoJSON.
        """
        stub = {"type": "FeatureCollection", "features": []}
        content = json.dumps(stub)
        return StreamingResponse(
            iter([content]),
            media_type="application/geo+json",
            headers={
                "Content-Disposition": f'attachment; filename="{layer_id}.geojson"'
            },
        )

    async def export_csv(self, dataset: str) -> StreamingResponse:
        """
        TODO: Query the appropriate table and stream CSV rows.
        """
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["segment_id", "name", "flood_risk_score", "centrality_score"])
        # TODO: add rows from DB query

        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="{dataset}.csv"'
            },
        )

    async def export_scenario(self, scenario_id: str) -> StreamingResponse:
        """
        TODO: Load a saved simulation result from the DB and return as JSON.
        """
        stub = {"scenario_id": scenario_id, "results": {}}
        content = json.dumps(stub)
        return StreamingResponse(
            iter([content]),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="scenario_{scenario_id}.json"'
            },
        )
