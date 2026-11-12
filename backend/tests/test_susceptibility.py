"""
Tests for Flood Susceptibility endpoints (/api/v1/susceptibility).
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_susceptibility_layer(client: AsyncClient):
    response = await client.get("/api/v1/susceptibility/layer?rain_mm=100")
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) > 0
    first = data["features"][0]
    assert "geometry" in first
    assert first["geometry"]["type"] == "Polygon"
    assert "properties" in first
    props = first["properties"]
    assert "cell_id" in props
    assert "risk_score" in props
    assert 0.0 <= props["risk_score"] <= 1.0
    assert "risk_label" in props
    assert props["risk_label"] in ("low", "medium", "high", "very_high")
    assert "zone" in props


@pytest.mark.asyncio
async def test_get_model_metrics(client: AsyncClient):
    response = await client.get("/api/v1/susceptibility/model-metrics")
    assert response.status_code == 200
    data = response.json()
    assert data["model_type"] == "Gradient Boosting"
    assert data["precision"] > 0.4
    assert data["recall"] > 0.4
    assert data["f1_score"] > 0.4
    assert data["roc_auc"] > 0.8
    assert data["training_sample_size"] > 50000
    assert data["validation_sample_size"] > 10000
    assert "feature_importances" in data
    assert len(data["feature_importances"]) > 0
    assert "confusion_matrix" in data
    cm = data["confusion_matrix"]
    assert cm["true_positive"] > 0
    assert cm["true_negative"] > 0


@pytest.mark.asyncio
async def test_predict_custom_location_score(client: AsyncClient):
    # Silk Board coordinates
    response = await client.post(
        "/api/v1/susceptibility/score",
        json={"lat": 12.9172, "lon": 77.6229, "rain_24h_mm": 100.0},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["lat"] == 12.9172
    assert data["lon"] == 77.6229
    assert 0.0 <= data["risk_score"] <= 1.0
    assert data["risk_label"] in ("low", "medium", "high", "very_high")
    assert "contributing_factors" in data
    assert "nearest_cell_id" in data
    assert data["nearest_cell_id"] is not None


@pytest.mark.asyncio
async def test_predict_score_with_interventions(client: AsyncClient):
    baseline = await client.post(
        "/api/v1/susceptibility/score",
        json={"lat": 12.9172, "lon": 77.6229, "rain_24h_mm": 150.0},
    )
    improved = await client.post(
        "/api/v1/susceptibility/score",
        json={
            "lat": 12.9172,
            "lon": 77.6229,
            "rain_24h_mm": 150.0,
            "drain_capacity_boost_pct": 30.0,
            "desilting": True,
        },
    )
    assert baseline.status_code == 200
    assert improved.status_code == 200
    assert improved.json()["risk_score"] <= baseline.json()["risk_score"]


@pytest.mark.asyncio
async def test_what_if_scenario_simulation(client: AsyncClient):
    response = await client.post(
        "/api/v1/susceptibility/scenario",
        json={
            "rain_24h_mm": 120.0,
            "drain_capacity_boost_pct": 20.0,
            "desilting": True,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_cells"] > 800
    assert "cells_flooded" in data
    assert "total_people_at_risk" in data
    assert len(data["zone_summary"]) > 0
    assert len(data["top_risk_cells"]) > 0


@pytest.mark.asyncio
async def test_get_zones_summary(client: AsyncClient):
    response = await client.get("/api/v1/susceptibility/zones?rain_mm=100")
    assert response.status_code == 200
    zones = response.json()
    assert len(zones) >= 8
    zone_names = {z["zone"] for z in zones}
    assert "Mahadevapura" in zone_names
    assert "Bommanahalli" in zone_names


@pytest.mark.asyncio
async def test_map_layer_susceptibility(client: AsyncClient):
    response = await client.get("/api/v1/map/layers/susceptibility")
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) > 0


@pytest.mark.asyncio
async def test_export_cell_risk_scores_csv(client: AsyncClient):
    response = await client.get("/api/v1/reports/export/cell-risk-scores")
    assert response.status_code == 200
    assert "cell_id" in response.text
    assert "flood_probability" in response.text


@pytest.mark.asyncio
async def test_seed_reference_data_endpoint(client: AsyncClient):
    response = await client.post("/api/v1/susceptibility/seed")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "seeded" in data
