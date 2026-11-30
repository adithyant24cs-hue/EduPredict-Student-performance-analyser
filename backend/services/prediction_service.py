
"""
Prediction service integration.

Reuses the existing trained EduPredict pipeline.
Does not retrain or replace the model.
"""

from app.predictor import (
    load_model,
    load_metadata,
    predict_student as run_prediction,
    get_required_features,
)

# Load the existing trained pipeline and metadata once.
try:
    MODEL = load_model()
    METADATA = load_metadata()
    MODEL_ERROR = None
except Exception as exc:
    MODEL = None
    METADATA = {}
    MODEL_ERROR = str(exc)


def get_prediction_features():
    """Return the exact features required by the trained model."""
    if MODEL is None:
        return {
            "ok": False,
            "error": f"Model unavailable: {MODEL_ERROR}",
        }

    return {
        "ok": True,
        "required_features": get_required_features(MODEL),
        "total_features": len(get_required_features(MODEL)),
    }


def predict_student(features: dict):
    """
    Generate a dropout prediction using the existing model.
    All original validation and safeguards are preserved.
    """

    if MODEL is None:
        return {
            "ok": False,
            "error": f"Model unavailable: {MODEL_ERROR}",
        }

    return run_prediction(
        MODEL,
        features,
        METADATA
    )
