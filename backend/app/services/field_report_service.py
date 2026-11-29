"""
Field Flood Report Service
──────────────────────────
Ingests crowdsourced / field-team waterlogging observations, cross-checks each
report against the ML model's prediction and threshold at that cell, and
persists records to a local JSONL file under CACHE_DIR.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import uuid

from app.core.config import settings
from app.schemas.field_reports import (
    FieldFloodReportCreate,
    FieldFloodReportListResponse,
    FieldFloodReportRecord,
)
from app.services.ml_service import ml_service
from app.services.threshold_service import threshold_service

logger = logging.getLogger(__name__)


class FieldReportService:
    """Service for storing and cross-validating field flood reports."""

    def __init__(self) -> None:
        self._store_path = Path(settings.CACHE_DIR) / "field_flood_reports.jsonl"
        self._records: list[FieldFloodReportRecord] | None = None

    def _load(self) -> list[FieldFloodReportRecord]:
        if self._records is not None:
            return self._records
        loaded: list[FieldFloodReportRecord] = []
        if self._store_path.is_file():
            try:
                with open(self._store_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            loaded.append(FieldFloodReportRecord.model_validate_json(line))
            except Exception as exc:
                logger.warning("Failed to load field flood reports (%s)", exc)
        self._records = loaded
        return self._records

    def submit_report(self, payload: FieldFloodReportCreate) -> FieldFloodReportRecord:
        records = self._load()

        pred = ml_service.predict_location(
            lat=payload.lat,
            lon=payload.lon,
            rain_24h_mm=payload.rain_24h_mm,
        )
        cid = pred.get("nearest_cell_id")

        thresh_mm: float | None = None
        if cid:
            t_df = threshold_service._compute_all_thresholds_df()
            if not t_df.empty:
                m = t_df[t_df["cell_id"] == cid]
                if not m.empty:
                    thresh_mm = round(float(m.iloc[0]["threshold_rain_mm"]), 1)

        observed_flood = 1 if payload.depth_cm >= 15.0 else 0
        predicted_flood = int(pred.get("flood_predicted", 0))
        agreement = observed_flood == predicted_flood

        record = FieldFloodReportRecord(
            report_id=str(uuid.uuid4())[:8],
            reported_at=datetime.now(timezone.utc).isoformat(),
            lat=payload.lat,
            lon=payload.lon,
            depth_cm=payload.depth_cm,
            rain_24h_mm=payload.rain_24h_mm,
            reporter_type=payload.reporter_type,
            notes=payload.notes,
            photo_url=payload.photo_url,
            nearest_cell_id=cid,
            zone=pred.get("zone"),
            model_risk_score=float(pred.get("risk_score", 0.0)),
            model_risk_label=str(pred.get("risk_label", "low")),
            model_flood_predicted=predicted_flood,
            threshold_rain_mm=thresh_mm,
            model_agreement=agreement,
        )

        records.insert(0, record)
        try:
            self._store_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._store_path, "a", encoding="utf-8") as f:
                f.write(record.model_dump_json() + "\n")
        except Exception as exc:
            logger.warning("Could not persist field flood report (%s)", exc)

        return record

    def list_reports(self, zone: str | None = None, limit: int = 100) -> FieldFloodReportListResponse:
        records = self._load()
        filtered = [r for r in records if (zone is None or r.zone == zone)]
        total = len(filtered)
        agree_cnt = sum(1 for r in filtered if r.model_agreement)
        rate = round(100.0 * agree_cnt / total, 1) if total > 0 else 0.0
        return FieldFloodReportListResponse(
            total=total,
            agreement_rate_pct=rate,
            reports=filtered[:limit],
        )


field_report_service = FieldReportService()
