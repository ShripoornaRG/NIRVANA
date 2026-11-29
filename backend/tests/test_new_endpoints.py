"""
Integration tests for Drainage, Thresholds (P0), Risk Analysis (P1/P2),
and Live Rainfall Alerts (P3) endpoints.
"""

import pytest
from httpx import AsyncClient


# ── Drainage endpoints ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_drainage_health_and_segments(client: AsyncClient):
    health = await client.get("/api/v1/drainage/health")
    assert health.status_code == 200
    h = health.json()
    assert h["total_segments"] > 0
    assert h["total_network_km"] > 0

    segs = await client.get("/api/v1/drainage/segments?limit=10")
    assert segs.status_code == 200
    s = segs.json()
    assert len(s["segments"]) == 10

    cells = await client.get("/api/v1/drainage/cells?limit=10")
    assert cells.status_code == 200
    assert len(cells.json()["cells"]) == 10

    zones = await client.get("/api/v1/drainage/zones?rain_mm=100")
    assert zones.status_code == 200
    assert len(zones.json()) == 8


@pytest.mark.asyncio
async def test_drainage_intervention(client: AsyncClient):
    resp = await client.post(
        "/api/v1/drainage/intervention",
        json={
            "rain_24h_mm": 150.0,
            "drain_capacity_boost_pct": 25.0,
            "desilting": True,
            "fix_choke_points": True,
            "clear_encroachment": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_cells"] == 881
    assert data["scenario_cells_flooded"] <= data["baseline_cells_flooded"]


# ── P0 Threshold & Capacity endpoints ────────────────────────────────────────

@pytest.mark.asyncio
async def test_threshold_and_capacity_endpoints(client: AsyncClient):
    layer = await client.get("/api/v1/threshold/layer")
    assert layer.status_code == 200
    ld = layer.json()
    assert ld["type"] == "FeatureCollection"
    assert ld["stats"]["total_cells"] == 881
    assert len(ld["features"]) == 881

    cap = await client.get("/api/v1/threshold/capacity")
    assert cap.status_code == 200
    cd = cap.json()
    assert cd["type"] == "FeatureCollection"
    assert cd["stats"]["total_cells"] == 881

    summary = await client.get("/api/v1/threshold/summary")
    assert summary.status_code == 200
    sd = summary.json()
    assert len(sd["top_critical_cells"]) == 20
    assert len(sd["zone_breakdown"]) == 8


# ── P1 & P2 Risk Analysis endpoints ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_risk_analysis_endpoints(client: AsyncClient):
    md = await client.post(
        "/api/v1/risk/multi-day",
        json={"daily_rain_mm": [25.0, 35.0, 120.0]},
    )
    assert md.status_code == 200
    assert md.json()["total_cells"] == 881

    ot = await client.post(
        "/api/v1/risk/onset-timing",
        json={"rain_24h_mm": 150.0, "peak_fraction": 0.4},
    )
    assert ot.status_code == 200
    assert "cells" in ot.json()

    lo = await client.post(
        "/api/v1/risk/lake-overflow",
        json={"rain_mm": 150.0},
    )
    assert lo.status_code == 200
    assert "lake_risks" in lo.json()

    dp = await client.get("/api/v1/risk/drain-priority?top_n=25")
    assert dp.status_code == 200
    assert len(dp.json()["segments"]) == 25

    rc = await client.get("/api/v1/risk/curve")
    assert rc.status_code == 200
    assert len(rc.json()["city_curve"]) == 11

    eq = await client.get("/api/v1/risk/equity?rain_mm=100")
    assert eq.status_code == 200
    assert eq.json()["total_cells"] == 881

    rp = await client.get("/api/v1/risk/return-period?top_n=20")
    assert rp.status_code == 200
    assert rp.json()["total_cells"] == 881
    assert len(rp.json()["cells"]) == 20


# ── P3 Live Rainfall & Alerts endpoints ──────────────────────────────────────

@pytest.mark.asyncio
async def test_live_rainfall_and_alerts_override(client: AsyncClient):
    rain = await client.get("/api/v1/live/rainfall?override_rain_mm=80")
    assert rain.status_code == 200
    rd = rain.json()
    assert rd["source"] == "override"
    assert rd["today_rain_mm"] == 80.0

    alerts = await client.get("/api/v1/live/alerts?override_rain_mm=120")
    assert alerts.status_code == 200
    ad = alerts.json()
    assert ad["alert_level"] in {"GREEN", "YELLOW", "ORANGE", "RED"}
    assert ad["total_cells"] == 881
    assert ad["cells_exceeding_threshold"] > 0


# ── Health & Compression ─────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_ready_and_gzip(client: AsyncClient):
    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    r = ready.json()
    assert r["status"] == "ready"
    assert r["ml_model_loaded"] is True
    assert r["grid_cells"] == 881

    layer = await client.get(
        "/api/v1/threshold/layer",
        headers={"Accept-Encoding": "gzip"},
    )
    assert layer.status_code == 200
    assert layer.headers.get("content-encoding") == "gzip"


# ── Field Flood Report Ingestion ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_submit_and_list_field_reports(client: AsyncClient):
    submit = await client.post(
        "/api/v1/reports/submit",
        json={
            "lat": 12.9172,
            "lon": 77.6229,
            "depth_cm": 35.0,
            "rain_24h_mm": 150.0,
            "reporter_type": "field_team",
            "notes": "Silk Board underpass waterlogging",
        },
    )
    assert submit.status_code == 200
    rec = submit.json()
    assert rec["nearest_cell_id"] is not None
    assert rec["threshold_rain_mm"] is not None
    assert isinstance(rec["model_agreement"], bool)

    listing = await client.get("/api/v1/reports/live")
    assert listing.status_code == 200
    ld = listing.json()
    assert ld["total"] >= 1
    assert any(r["report_id"] == rec["report_id"] for r in ld["reports"])


# ── New Layer Exports ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_export_new_layers(client: AsyncClient):
    t_geo = await client.get("/api/v1/reports/export/thresholds?format=geojson")
    assert t_geo.status_code == 200
    assert "rainfall_thresholds.geojson" in t_geo.headers.get("content-disposition", "")

    t_csv = await client.get("/api/v1/reports/export/thresholds?format=csv")
    assert t_csv.status_code == 200
    assert "threshold_rain_mm" in t_csv.text

    dp_csv = await client.get("/api/v1/reports/export/drain-priority?top_n=20")
    assert dp_csv.status_code == 200
    assert "priority_score" in dp_csv.text

    eq_csv = await client.get("/api/v1/reports/export/equity?rain_mm=100")
    assert eq_csv.status_code == 200
    assert "vulnerability_index" in eq_csv.text
