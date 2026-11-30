import json
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.core.config import MODELS_DIR

META_FILE = MODELS_DIR / "academic_performance_metadata.json"

_CACHE: dict[str, Any] = {}


def _load_meta() -> dict[str, Any]:
    if not META_FILE.exists():
        raise FileNotFoundError("Academic performance metadata not found. Run ml/training/train_academic_model.py.")
    if "meta" not in _CACHE:
        _CACHE["meta"] = json.loads(META_FILE.read_text(encoding="utf-8"))
    return _CACHE["meta"]


def _load_pipeline(filename: str):
    if filename not in _CACHE:
        path = MODELS_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Academic performance model file missing: {filename}")
        _CACHE[filename] = joblib.load(path)
    return _CACHE[filename]


def get_academic_schema() -> dict[str, Any]:
    meta = _load_meta()
    return {
        "ok": True,
        "model_family": meta.get("model_family"),
        "trained_at": meta.get("trained_at"),
        "leakage_note": meta.get("leakage_note"),
        "feature_descriptions": meta.get("feature_descriptions", {}),
        "tracks": meta.get("tracks", {}),
    }


def _performance_category(g3: float) -> str:
    if g3 < 10:
        return "Fail (<10)"
    if g3 < 12:
        return "Sufficient (10–11.9)"
    if g3 < 14:
        return "Satisfactory (12–13.9)"
    if g3 < 16:
        return "Good (14–15.9)"
    return "Very Good (16–20)"


def predict_academic_performance(
    subject: str,
    feature_set: str,
    inputs: dict[str, Any],
) -> dict[str, Any]:
    meta = _load_meta()
    tracks = meta.get("tracks", {})
    if subject not in tracks:
        return {"ok": False, "error": f"Unknown subject track '{subject}'. Choose 'math' or 'portuguese'."}

    track = tracks[subject]
    feature_sets = track.get("feature_sets", {})
    if feature_set not in feature_sets:
        return {"ok": False, "error": f"Unknown feature set '{feature_set}'. Choose 'early' or 'midterm'."}

    spec = feature_sets[feature_set]
    required = spec["features"]
    allowed = spec.get("allowed_values", {})
    ranges = spec.get("numeric_ranges", {})

    clean: dict[str, Any] = {}
    missing: list[str] = []
    invalid: dict[str, str] = {}
    warnings: list[str] = []

    for col in required:
        if col not in inputs or inputs[col] is None or str(inputs[col]).strip() == "":
            missing.append(col)
            continue
        raw = inputs[col]
        if col in allowed:
            val = str(raw).strip()
            if val not in allowed[col]:
                invalid[col] = f"Allowed values: {allowed[col]}"
            else:
                clean[col] = val
        else:
            try:
                num = float(raw)
                if not np.isfinite(num):
                    raise ValueError
                low, high = ranges.get(col, [0.0, 100.0])
                if num < 0:
                    invalid[col] = "Cannot be negative"
                    continue
                if not (low <= num <= high):
                    warnings.append(
                        f"{col}={num:g} is outside training range ({low:g} to {high:g})."
                    )
                clean[col] = num
            except (TypeError, ValueError):
                invalid[col] = "Must be a finite number"

    if missing or invalid:
        return {
            "ok": False,
            "missing_features": missing,
            "invalid_features": invalid,
            "warnings": warnings,
            "error": (
                f"Prediction not made: {len(missing)} missing and {len(invalid)} invalid field(s)."
            ),
        }

    reg_pipe = _load_pipeline(spec["reg_model_file"])
    cls_pipe = _load_pipeline(spec["cls_model_file"])
    frame = pd.DataFrame([clean])[required]

    raw_g3 = float(reg_pipe.predict(frame)[0])
    predicted_g3 = round(float(np.clip(raw_g3, 0.0, 20.0)), 2)
    rmse = float(spec["uncertainty_rmse"])
    interval_low = round(max(0.0, predicted_g3 - rmse), 2)
    interval_high = round(min(20.0, predicted_g3 + rmse), 2)

    at_risk_prob = float(cls_pipe.predict_proba(frame)[0][1])
    status_label = "At Risk" if at_risk_prob >= 0.5 or predicted_g3 < 10.0 else "On Track (Pass)"

    suggestions = []
    if float(clean["studytime"]) <= 1:
        suggestions.append("Weekly study time is <2 hours; raising to 2–5+ hours/week is strongly associated with better outcomes.")
    if float(clean["failures"]) > 0:
        suggestions.append(f"Student has {int(clean['failures'])} past failure(s); targeted remedial tutoring is recommended.")
    if float(clean["absences"]) > 10:
        suggestions.append(f"High absence count ({int(clean['absences'])}); monitor attendance barriers early.")
    if clean.get("schoolsup") == "no" and (predicted_g3 < 12 or at_risk_prob >= 0.4):
        suggestions.append("Consider enrolling in school extra educational support.")
    if not suggestions:
        suggestions.append("Current indicators look steady; maintain regular study routine and attendance.")

    return {
        "ok": True,
        "subject": subject,
        "feature_set": feature_set,
        "regressor_model": spec["selected_regressor"],
        "classifier_model": spec["selected_classifier"],
        "predicted_g3": predicted_g3,
        "scale_max": 20.0,
        "uncertainty_rmse": rmse,
        "confidence_interval": [interval_low, interval_high],
        "performance_category": _performance_category(predicted_g3),
        "at_risk_probability": round(at_risk_prob, 4),
        "status": status_label,
        "top_features": spec.get("top_features", {}),
        "warnings": warnings,
        "recommendations": suggestions,
        "disclaimer": (
            "Estimate trained on the UCI secondary-school Student Performance dataset (Portuguese 0–20 scale). "
            "Use for academic guidance only."
        ),
    }
