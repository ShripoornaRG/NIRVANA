"""
Susceptibility Service
───────────────────────
Loads the trained ML susceptibility model and serves predictions.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.susceptibility import (
    ConfusionMatrix,
    ModelMetricsResponse,
    SusceptibilityLayer,
    SusceptibilityScoreRequest,
    SusceptibilityScoreResponse,
)


class SusceptibilityService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_layer(self) -> SusceptibilityLayer:
        """
        TODO: SELECT ST_AsGeoJSON(geom), risk_score FROM susceptibility_grid
        """
        return SusceptibilityLayer(features=[])

    async def get_model_metrics(self) -> ModelMetricsResponse:
        """
        TODO: Load metrics JSON stored alongside the trained model artefact.
        """
        return ModelMetricsResponse(
            model_type="RandomForest",
            precision=0.0,
            recall=0.0,
            f1_score=0.0,
            roc_auc=None,
            confusion_matrix=ConfusionMatrix(
                true_positive=0, false_positive=0, true_negative=0, false_negative=0
            ),
            training_sample_size=0,
            validation_sample_size=0,
            notes="Model not yet trained.",
        )

    async def predict(self, request: SusceptibilityScoreRequest) -> SusceptibilityScoreResponse:
        """
        TODO:
          1. Extract spatial features for (lat, lon) using GeoAlchemy2 / rasterio.
          2. Run model.predict_proba([[features]])[0][1].
          3. Map score → label (low / medium / high / very_high).
        """
        return SusceptibilityScoreResponse(
            lat=request.lat,
            lon=request.lon,
            risk_score=0.0,
            risk_label="low",
            contributing_factors={},
        )
