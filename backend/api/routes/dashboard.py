
from fastapi import APIRouter, HTTPException

from backend.database.connection import get_connection

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard/summary")
def dashboard_summary():
    """
    Return dashboard statistics from SQLite.

    Risk counts use each student's latest prediction only.
    """

    try:
        with get_connection() as connection:

            total_students = connection.execute(
                "SELECT COUNT(*) FROM students"
            ).fetchone()[0]

            total_predictions = connection.execute(
                "SELECT COUNT(*) FROM predictions"
            ).fetchone()[0]

            latest_predictions = connection.execute(
                """
                SELECT p.student_id, p.risk_score, p.risk_level
                FROM predictions p
                INNER JOIN (
                    SELECT student_id, MAX(id) AS latest_id
                    FROM predictions
                    GROUP BY student_id
                ) latest ON p.id = latest.latest_id
                """
            ).fetchall()

            high_risk = 0
            medium_risk = 0
            low_risk = 0

            for prediction in latest_predictions:
                risk = prediction["risk_level"]

                if risk == "High":
                    high_risk += 1
                elif risk == "Medium":
                    medium_risk += 1
                elif risk == "Low":
                    low_risk += 1

            average_probability = connection.execute(
                """
                SELECT AVG(risk_score)
                FROM predictions
                """
            ).fetchone()[0]

        return {
            "total_students": total_students,
            "total_predictions": total_predictions,
            "students_with_predictions": len(latest_predictions),
            "high_risk_students": high_risk,
            "medium_risk_students": medium_risk,
            "low_risk_students": low_risk,
            "average_dropout_probability": (
                round(average_probability, 4)
                if average_probability is not None
                else None
            )
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve dashboard statistics."
        ) from exc
