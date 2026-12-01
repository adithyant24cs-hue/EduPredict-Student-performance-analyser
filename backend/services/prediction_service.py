"""
Prediction service integration.

Reuses the existing trained EduPredict pipeline.
Does not retrain or replace the model.
"""

from app.predictor import (
    get_alert_threshold,
    get_required_features,
    load_metadata,
    load_model,
    predict_student as run_prediction,
)
from app.utils import CODE_LABELS, YES_NO_FEATURES, build_form_spec

MODEL_VERSION = "sem1-logistic-regression"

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

    required = get_required_features(MODEL)
    return {
        "ok": True,
        "model_version": MODEL_VERSION,
        "model_name": METADATA.get("model_name", "Logistic Regression"),
        "feature_set": METADATA.get("feature_set", "sem1"),
        "alert_threshold": get_alert_threshold(METADATA),
        "required_features": required,
        "total_features": len(required),
        "form_groups": build_form_spec(required, METADATA),
        "code_labels": CODE_LABELS,
        "yes_no_features": sorted(YES_NO_FEATURES),
        "smoke_test_sample": METADATA.get("smoke_test", {}).get("row"),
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

    result = run_prediction(
        MODEL,
        features,
        METADATA,
    )
    result["model_version"] = MODEL_VERSION
    return result


def validate_dropout_schema_compatibility(columns: set[str]) -> dict:
    """Verify whether mapped columns cover the exact 20 features required by the dropout model."""
    if MODEL is None:
        return {
            "compatible": False,
            "required_features": [],
            "present_features": [],
            "missing_features": [],
            "message": f"Model unavailable: {MODEL_ERROR}",
        }
    required = get_required_features(MODEL)
    present = [col for col in required if col in columns]
    missing = [col for col in required if col not in columns]
    compatible = len(missing) == 0
    if compatible:
        message = "All 20 required dropout model features are mapped and ready."
    else:
        preview = ", ".join(missing[:6]) + ("..." if len(missing) > 6 else "")
        message = (
            f"Incompatible with {MODEL_VERSION}: missing {len(missing)} of {len(required)} "
            f"required enrollment/sem1 features ({preview}). Semester marksheets alone cannot "
            f"substitute missing model features."
        )
    return {
        "compatible": compatible,
        "model_version": MODEL_VERSION,
        "required_features": required,
        "present_features": present,
        "missing_features": missing,
        "message": message,
    }
