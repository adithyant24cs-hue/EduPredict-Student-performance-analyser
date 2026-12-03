from fastapi import APIRouter, HTTPException, Query

from app.predictor import load_metadata
from backend.database.connection import get_connection

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard/summary")
def dashboard_summary(
    days: int | None = Query(default=None, ge=1, le=3650),
):
    """
    Return dashboard statistics from SQLite.

    Risk counts use each student's latest prediction only.
    Average dropout probability is calculated across saved prediction records
    (filtered by `days` when a date window is supplied).
    """
    try:
        where_clauses = ["COALESCE(prediction_type, 'dropout') = 'dropout'"]
        p_where_clauses = ["COALESCE(p.prediction_type, 'dropout') = 'dropout'"]
        params: list = []
        if days is not None:
            where_clauses.append("created_at >= datetime('now', ?)")
            p_where_clauses.append("p.created_at >= datetime('now', ?)")
            params.append(f"-{days} days")

        pred_where_sql = "WHERE " + " AND ".join(where_clauses)
        p_pred_where_sql = "WHERE " + " AND ".join(p_where_clauses)

        with get_connection() as connection:
            total_students = connection.execute(
                "SELECT COUNT(*) FROM students"
            ).fetchone()[0]

            total_predictions = connection.execute(
                f"SELECT COUNT(*) FROM predictions {pred_where_sql}",
                params,
            ).fetchone()[0]

            all_time_predictions = connection.execute(
                "SELECT COUNT(*) FROM predictions WHERE COALESCE(prediction_type, 'dropout') = 'dropout'"
            ).fetchone()[0]

            latest_predictions = connection.execute(
                """
                SELECT p.student_id, p.risk_score, p.risk_level
                FROM predictions p
                INNER JOIN (
                    SELECT student_id, MAX(id) AS latest_id
                    FROM predictions
                    WHERE COALESCE(prediction_type, 'dropout') = 'dropout'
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
                f"SELECT AVG(risk_score) FROM predictions {pred_where_sql}",
                params,
            ).fetchone()[0]

            activity_rows = connection.execute(
                f"""
                SELECT DATE(created_at) AS date,
                       COUNT(*) AS predictions,
                       SUM(CASE WHEN risk_level = 'High' THEN 1 ELSE 0 END) AS high_risk,
                       AVG(risk_score) AS avg_probability
                FROM predictions
                {pred_where_sql}
                GROUP BY DATE(created_at)
                ORDER BY DATE(created_at) ASC
                LIMIT 30
                """,
                params,
            ).fetchall()

            recent_pred_rows = connection.execute(
                f"""
                SELECT p.id, p.student_id, s.student_id AS student_code,
                       s.student_name, p.risk_score, p.risk_level,
                       p.model_version, p.created_at
                FROM predictions p
                JOIN students s ON s.id = p.student_id
                {p_pred_where_sql}
                ORDER BY p.created_at DESC, p.id DESC
                LIMIT 6
                """,
                params,
            ).fetchall()

            recent_student_rows = connection.execute(
                """
                SELECT id, student_id, student_name, department, semester, created_at
                FROM students
                ORDER BY created_at DESC, id DESC
                LIMIT 6
                """
            ).fetchall()

            dept_rows = connection.execute(
                """
                SELECT COALESCE(NULLIF(TRIM(department), ''), 'Unspecified') AS department,
                       COUNT(*) AS count
                FROM students
                GROUP BY COALESCE(NULLIF(TRIM(department), ''), 'Unspecified')
                ORDER BY count DESC
                LIMIT 8
                """
            ).fetchall()

            latest_academic = connection.execute(
                """
                SELECT p.student_id, p.risk_level
                FROM predictions p
                INNER JOIN (
                    SELECT student_id, MAX(id) AS latest_id
                    FROM predictions
                    WHERE prediction_type = 'academic'
                    GROUP BY student_id
                ) latest_ac ON p.id = latest_ac.latest_id
                """
            ).fetchall()

        acad_assessed = len(latest_academic)
        acad_at_risk = sum(1 for row in latest_academic if row["risk_level"] == "At Risk")
        acad_on_track = sum(1 for row in latest_academic if row["risk_level"] and row["risk_level"] != "At Risk")

        metadata = load_metadata()
        test_metrics = metadata.get("test_metrics", {})
        alert_th = float(metadata.get("alert_threshold", 0.4))
        at_threshold = test_metrics.get(f"threshold_{alert_th:.2f}", {})
        training = metadata.get("training", {})

        model_overview = {
            "model_name": metadata.get("model_name", "Logistic Regression"),
            "feature_set": metadata.get("feature_set", "sem1"),
            "n_features": len(metadata.get("features", [])),
            "alert_threshold": alert_th,
            "roc_auc": test_metrics.get("roc_auc"),
            "recall_at_threshold": at_threshold.get("recall"),
            "precision_at_threshold": at_threshold.get("precision"),
            "n_train": training.get("n_train"),
            "n_test": training.get("n_test"),
        }

        students_with_predictions = len(latest_predictions)
        return {
            "total_students": total_students,
            "total_predictions": total_predictions,
            "all_time_predictions": all_time_predictions,
            "students_with_predictions": students_with_predictions,
            "students_awaiting_prediction": max(0, total_students - students_with_predictions),
            "high_risk_students": high_risk,
            "medium_risk_students": medium_risk,
            "low_risk_students": low_risk,
            "academic_assessed": acad_assessed,
            "academic_at_risk": acad_at_risk,
            "academic_on_track": acad_on_track,
            "average_dropout_probability": (
                round(float(average_probability), 4)
                if average_probability is not None
                else None
            ),
            "days_filter": days,
            "activity_over_time": [
                {
                    "date": row["date"],
                    "predictions": row["predictions"],
                    "high_risk": row["high_risk"] or 0,
                    "avg_probability": (
                        round(float(row["avg_probability"]), 4)
                        if row["avg_probability"] is not None
                        else None
                    ),
                }
                for row in activity_rows
            ],
            "recent_predictions": [dict(row) for row in recent_pred_rows],
            "recent_students": [dict(row) for row in recent_student_rows],
            "department_breakdown": [dict(row) for row in dept_rows],
            "model_overview": model_overview,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve dashboard statistics.",
        ) from exc
