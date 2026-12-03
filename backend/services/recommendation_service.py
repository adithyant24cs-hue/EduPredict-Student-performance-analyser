import json

import pandas as pd

from app.recommendations import (
    generate_recommendations,
    recommendations_to_text,
    weekly_study_plan,
)
from backend.database.connection import get_connection
from backend.services.analytics_service import get_academic_summary


def _latest_prediction_for_engine(student_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT risk_score, risk_level, model_version, details_json, created_at
            FROM predictions
            WHERE student_id = ?
              AND COALESCE(prediction_type, 'dropout') = 'dropout'
            ORDER BY id DESC
            LIMIT 1
            """,
            (student_id,),
        ).fetchone()
    if row is None:
        return None
    details = {}
    if row["details_json"]:
        try:
            details = json.loads(row["details_json"])
        except json.JSONDecodeError:
            details = {}
    return {
        "ok": True,
        "dropout_probability": row["risk_score"],
        "risk_level": row["risk_level"],
        "alert_threshold": details.get("alert_threshold", 0.40),
        "drivers_up": details.get("drivers_up", []),
        "drivers_down": details.get("drivers_down", []),
        "model_version": row["model_version"],
        "created_at": row["created_at"],
    }


def get_recommendations(student_id: int, hours_per_week: float = 15.0):
    """
    Generate recommendations using the existing EduPredict
    recommendation engine, stored academic records, and latest dropout prediction.
    """
    analysis = get_academic_summary(student_id)
    if analysis.get("error") == "Student not found.":
        return analysis

    prediction = _latest_prediction_for_engine(student_id)

    if not analysis.get("ok"):
        recommendation_result = generate_recommendations(
            analysis=None,
            prediction=prediction,
        )
        return {
            "ok": bool(prediction),
            "student": analysis.get("student"),
            "latest_prediction": prediction,
            "message": analysis.get("error", "Academic analysis is not available."),
            "recommendations": recommendation_result,
            "weekly_study_plan": [],
            "recommendations_text": recommendations_to_text(recommendation_result),
            "hours_per_week": hours_per_week,
        }

    analysis_for_engine = dict(analysis)
    analysis_for_engine["clean_df"] = pd.DataFrame(
        analysis.get("subject_details", [])
    )

    recommendation_result = generate_recommendations(
        analysis=analysis_for_engine,
        prediction=prediction,
    )

    study_plan = weekly_study_plan(
        analysis_for_engine,
        hours_per_week=hours_per_week,
    )

    return {
        "ok": True,
        "student": analysis.get("student"),
        "latest_prediction": prediction,
        "recommendations": recommendation_result,
        "weekly_study_plan": study_plan.to_dict(orient="records"),
        "recommendations_text": recommendations_to_text(recommendation_result),
        "hours_per_week": hours_per_week,
    }
