
import pandas as pd

from app.recommendations import (
    generate_recommendations,
    weekly_study_plan,
    recommendations_to_text,
)
from backend.services.analytics_service import get_academic_summary


def get_recommendations(student_id: int, hours_per_week: float = 15.0):
    """
    Generate recommendations using the existing EduPredict
    recommendation engine and stored academic records.
    """

    analysis = get_academic_summary(student_id)

    if analysis.get("error") == "Student not found.":
        return analysis

    # Handle students who have no academic records yet.
    if not analysis.get("ok"):
        recommendation_result = generate_recommendations()

        return {
            "ok": False,
            "student": analysis.get("student"),
            "message": analysis.get(
                "error", "Academic analysis is not available."
            ),
            "recommendations": recommendation_result,
            "weekly_study_plan": [],
            "recommendations_text": recommendations_to_text(
                recommendation_result
            ),
        }

    # Reconstruct the DataFrame required by the existing
    # weekly_study_plan() function.
    analysis_for_engine = dict(analysis)
    analysis_for_engine["clean_df"] = pd.DataFrame(
        analysis.get("subject_details", [])
    )

    recommendation_result = generate_recommendations(
        analysis=analysis_for_engine
    )

    study_plan = weekly_study_plan(
        analysis_for_engine,
        hours_per_week=hours_per_week
    )

    return {
        "ok": True,
        "student": analysis.get("student"),
        "recommendations": recommendation_result,
        "weekly_study_plan": study_plan.to_dict(orient="records"),
        "recommendations_text": recommendations_to_text(
            recommendation_result
        ),
        "hours_per_week": hours_per_week,
    }
