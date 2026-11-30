from typing import Any

from fastapi import APIRouter

from app.predictor import load_metadata, load_model
from backend.core.config import MODELS_DIR, RESOURCE_ROOT
from ml.evaluation.evaluate_models import compute_dropout_test_evaluation
from ml.models.registry import load_academic_metadata

router = APIRouter(tags=["Models"])

_EVAL_CACHE: dict[str, Any] = {}


@router.get("/models/evaluation")
def get_models_evaluation():
    metadata = load_metadata()
    try:
        model = load_model()
    except Exception:
        model = None

    if "dropout_curves" not in _EVAL_CACHE:
        data_path = RESOURCE_ROOT / "data/processed/dropout_clean.csv"
        _EVAL_CACHE["dropout_curves"] = compute_dropout_test_evaluation(model, data_path)

    return {
        "dropout_model": {
            "model_name": metadata.get("model_name", "Logistic Regression"),
            "version": "sem1-logistic-regression",
            "dataset": "UCI Predict Students' Dropout and Academic Success (ID: 697)",
            "feature_set": metadata.get("feature_set", "sem1"),
            "target": metadata.get("target"),
            "n_features": len(metadata.get("features", [])),
            "alert_threshold": metadata.get("alert_threshold", 0.4),
            "training": metadata.get("training", {}),
            "test_metrics": metadata.get("test_metrics", {}),
            "model_comparison": metadata.get("model_comparison", []),
            "random_forest_top_features": metadata.get("random_forest_top_features", {}),
            "versions": metadata.get("versions", {}),
            "evaluation": _EVAL_CACHE["dropout_curves"],
        },
        "academic_models": load_academic_metadata(MODELS_DIR),
    }
