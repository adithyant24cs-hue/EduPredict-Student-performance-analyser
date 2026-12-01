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


def validate_academic_schema_compatibility(
    columns: set[str],
    subject: str = "math",
    feature_set: str = "early",
) -> dict[str, Any]:
    """
    Determine whether columns satisfy the UCI G3 prediction model, marksheet cohort analysis,
    or neither (with explicit missing-feature explanation).
    """
    meta = _load_meta()
    spec = meta.get("tracks", {}).get(subject, {}).get("feature_sets", {}).get(feature_set, {})
    required = list(spec.get("features", []))
    present_uci = [c for c in required if c in columns]
    missing_uci = [c for c in required if c not in columns]

    if required and not missing_uci:
        return {
            "mode": "uci_model",
            "compatible": True,
            "subject": subject,
            "feature_set": feature_set,
            "model_version": f"uci-{subject}-{feature_set}",
            "required_features": required,
            "missing_features": [],
            "message": f"Matched all {len(required)} features for UCI {subject} ({feature_set}) G3 forecast.",
        }

    marksheet_signals = {"subject", "marks_obtained", "marks", "percentage", "sgpa", "subjects"}
    lower_cols = {c.lower().strip() for c in columns}
    if lower_cols & marksheet_signals:
        return {
            "mode": "marksheet_analysis",
            "compatible": True,
            "subject": subject,
            "feature_set": feature_set,
            "model_version": "marksheet-cohort-evaluator-1.0",
            "required_features": required,
            "missing_features": missing_uci,
            "message": (
                "Marksheet columns detected. Running Academic Cohort Analysis (percentage, grade band, "
                "weak subjects, recommendations) without fabricating UCI G3 forecasts."
            ),
        }

    preview = ", ".join(missing_uci[:6]) + ("..." if len(missing_uci) > 6 else "")
    return {
        "mode": "incompatible",
        "compatible": False,
        "subject": subject,
        "feature_set": feature_set,
        "model_version": f"uci-{subject}-{feature_set}",
        "required_features": required,
        "missing_features": missing_uci,
        "message": (
            f"Missing {len(missing_uci)} UCI model features ({preview}) and no marksheet performance columns mapped."
        ),
    }


def _letter_grade_from_pct(pct: float) -> str:
    if pct >= 90:
        return "O"
    if pct >= 80:
        return "A+"
    if pct >= 70:
        return "A"
    if pct >= 60:
        return "B+"
    if pct >= 50:
        return "B"
    if pct >= 40:
        return "C"
    return "F"


def _academic_category_from_pct(pct: float) -> str:
    if pct >= 80:
        return "Very Good"
    if pct >= 65:
        return "Good"
    if pct >= 50:
        return "Satisfactory"
    if pct >= 40:
        return "Sufficient"
    return "At Risk (<40%)"


def analyze_academic_marksheet_record(record: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a student's marksheet record honestly (never fabricating UCI G3 predictions)."""
    subjects = record.get("subjects")
    if isinstance(subjects, list) and subjects:
        total_marks = 0.0
        total_max = 0.0
        weak_subjects: list[str] = []
        scored_subjects: list[dict[str, Any]] = []
        semesters: set[int] = set()
        for row in subjects:
            name = str(row.get("Subject") or row.get("subject") or "").strip()
            marks = row.get("Marks Obtained") if row.get("Marks Obtained") is not None else row.get("marks")
            max_m = row.get("Max Marks") if row.get("Max Marks") is not None else row.get("max_marks")
            sem = row.get("Semester") if row.get("Semester") is not None else row.get("semester")
            if sem is not None:
                try:
                    semesters.add(int(float(sem)))
                except (TypeError, ValueError):
                    pass
            try:
                m_val = float(marks)
                mx_val = float(max_m)
                if mx_val <= 0 or m_val < 0 or m_val > mx_val:
                    continue
            except (TypeError, ValueError):
                continue
            pct = (m_val / mx_val) * 100.0
            total_marks += m_val
            total_max += mx_val
            scored_subjects.append({
                "subject": name or "Unnamed",
                "marks": m_val,
                "max_marks": mx_val,
                "percentage": round(pct, 2),
                "grade": row.get("Grade") or _letter_grade_from_pct(pct),
            })
            if pct < 50.0:
                weak_subjects.append(f"{name} ({pct:.1f}%)")

        if total_max <= 0:
            return {
                "ok": False,
                "error": "No valid subject rows with both Marks Obtained and Max Marks (>0) found.",
            }
        overall_pct = round((total_marks / total_max) * 100.0, 2)
        sem_out = sorted(semesters)[0] if len(semesters) == 1 else record.get("semester")
    else:
        # Flat CSV/Excel row with marks + max_marks or percentage
        pct_raw = record.get("percentage")
        marks_raw = record.get("marks_obtained") if record.get("marks_obtained") is not None else record.get("marks")
        max_raw = record.get("max_marks") if record.get("max_marks") is not None else record.get("max")
        total_marks = 0.0
        total_max = 0.0
        weak_subjects = []
        scored_subjects = []
        if marks_raw is not None and max_raw is not None:
            try:
                total_marks = float(marks_raw)
                total_max = float(max_raw)
                if total_max <= 0 or total_marks < 0 or total_marks > total_max:
                    return {"ok": False, "error": "Marks must be between 0 and max_marks (>0)."}
                overall_pct = round((total_marks / total_max) * 100.0, 2)
                subj_name = str(record.get("subject") or "Overall")
                scored_subjects = [{"subject": subj_name, "marks": total_marks, "max_marks": total_max, "percentage": overall_pct, "grade": _letter_grade_from_pct(overall_pct)}]
                if overall_pct < 50.0:
                    weak_subjects.append(f"{subj_name} ({overall_pct:.1f}%)")
            except (TypeError, ValueError):
                return {"ok": False, "error": "Invalid numeric marks or max_marks value."}
        elif pct_raw is not None:
            try:
                overall_pct = round(float(pct_raw), 2)
                if not (0.0 <= overall_pct <= 100.0):
                    return {"ok": False, "error": "Percentage must be between 0 and 100."}
            except (TypeError, ValueError):
                return {"ok": False, "error": "Invalid percentage value."}
        else:
            return {"ok": False, "error": "Provide subject marks + max_marks or overall percentage."}
        sem_out = record.get("semester")

    attendance = record.get("attendance")
    attendance_val = None
    if attendance is not None and str(attendance).strip() != "":
        try:
            attendance_val = float(attendance)
        except (TypeError, ValueError):
            attendance_val = None

    grade = str(record.get("grade") or "").strip() or _letter_grade_from_pct(overall_pct)
    category = _academic_category_from_pct(overall_pct)
    status = "At Risk" if overall_pct < 40.0 or (attendance_val is not None and attendance_val < 75.0) else "On Track"

    recommendations: list[str] = []
    if weak_subjects:
        recommendations.append(f"Targeted coaching needed in: {', '.join(weak_subjects[:4])}.")
    if attendance_val is not None and attendance_val < 75.0:
        recommendations.append(f"Attendance is {attendance_val:.1f}% (below 75% minimum threshold).")
    if overall_pct < 50.0:
        recommendations.append("Schedule weekly structured study plan and mentor check-ins.")
    if not recommendations:
        recommendations.append("Strong current academic standing; sustain study consistency.")

    return {
        "ok": True,
        "analysis_mode": "marksheet_analysis",
        "model_version": "marksheet-cohort-evaluator-1.0",
        "current_percentage": overall_pct,
        "total_marks": round(total_marks, 2) if total_max > 0 else None,
        "total_max_marks": round(total_max, 2) if total_max > 0 else None,
        "grade": grade,
        "semester": sem_out,
        "sgpa": record.get("sgpa"),
        "attendance": attendance_val,
        "performance_category": category,
        "status": status,
        "predicted_g3": None,
        "weak_subjects": weak_subjects,
        "subjects": scored_subjects,
        "recommendations": recommendations,
        "indicators": {
            "subjects_evaluated": len(scored_subjects),
            "weak_subjects_count": len(weak_subjects),
            "attendance_pct": attendance_val,
        },
    }
