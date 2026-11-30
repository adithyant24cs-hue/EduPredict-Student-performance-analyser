
from fastapi import APIRouter, Body, HTTPException, Query

from backend.database.connection import get_connection
from backend.services.prediction_service import predict_student

router = APIRouter(tags=["Predictions"])

MODEL_VERSION = "sem1-logistic-regression"


@router.post("/predictions/dropout")
def predict_dropout(
    features: dict = Body(...),
    student_id: int | None = Query(default=None, gt=0)
):
    """
    Predict dropout risk using the existing trained model.

    If student_id is supplied, save the prediction in SQLite.
    """

    # Verify the student before generating a saved prediction.
    if student_id is not None:
        with get_connection() as connection:
            student = connection.execute(
                "SELECT id FROM students WHERE id = ?",
                (student_id,)
            ).fetchone()

        if student is None:
            raise HTTPException(
                status_code=404,
                detail="Student not found."
            )

    result = predict_student(features)

    # Do not save unsuccessful predictions.
    if not result.get("ok"):
        return result

    # Save only when a student ID is provided.
    if student_id is not None:
        try:
            with get_connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO predictions
                        (student_id, risk_score, risk_level, model_version)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        student_id,
                        result["dropout_probability"],
                        result["risk_level"],
                        MODEL_VERSION
                    )
                )

                result["prediction_record"] = {
                    "id": cursor.lastrowid,
                    "student_id": student_id,
                    "model_version": MODEL_VERSION,
                    "saved": True
                }

        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail="Prediction generated, but saving its history failed."
            ) from exc

    return result


@router.get("/predictions/history")
def prediction_history(
    student_id: int | None = Query(default=None, gt=0)
):
    """
    Retrieve saved prediction history.
    Optionally filter by student database ID.
    """

    try:
        with get_connection() as connection:

            if student_id is not None:
                rows = connection.execute(
                    """
                    SELECT p.id, p.student_id, s.student_name,
                           s.student_id AS student_code,
                           p.risk_score, p.risk_level,
                           p.model_version, p.created_at
                    FROM predictions p
                    JOIN students s ON s.id = p.student_id
                    WHERE p.student_id = ?
                    ORDER BY p.created_at DESC, p.id DESC
                    """,
                    (student_id,)
                ).fetchall()

            else:
                rows = connection.execute(
                    """
                    SELECT p.id, p.student_id, s.student_name,
                           s.student_id AS student_code,
                           p.risk_score, p.risk_level,
                           p.model_version, p.created_at
                    FROM predictions p
                    JOIN students s ON s.id = p.student_id
                    ORDER BY p.created_at DESC, p.id DESC
                    """
                ).fetchall()

        return {
            "items": [dict(row) for row in rows],
            "total": len(rows)
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve prediction history."
        ) from exc
