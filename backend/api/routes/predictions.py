import csv
import io
import json

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.database.connection import get_connection
from backend.services.notification_service import create_notification
from backend.services.prediction_service import (
    MODEL_VERSION,
    get_prediction_features,
    predict_student,
)

router = APIRouter(tags=["Predictions"])

ALLOWED_HISTORY_SORT = {
    "id": "p.id",
    "created_at": "p.created_at",
    "risk_score": "p.risk_score",
    "risk_level": "p.risk_level",
    "student_name": "s.student_name",
    "student_code": "s.student_id",
}


def _csv_safe(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


@router.get("/predictions/schema")
def prediction_schema():
    """Return the exact 20-feature form schema, allowed codes, and metadata."""
    result = get_prediction_features()
    if not result.get("ok"):
        raise HTTPException(status_code=503, detail=result.get("error", "Model unavailable."))
    return result


@router.post("/predictions/dropout")
def predict_dropout(
    features: dict = Body(...),
    student_id: int | None = Query(default=None, gt=0),
):
    """
    Predict dropout risk using the existing trained model.

    If student_id is supplied, save the prediction in SQLite.
    """
    student_row = None
    if student_id is not None:
        with get_connection() as connection:
            student_row = connection.execute(
                "SELECT id, student_id, student_name FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()

        if student_row is None:
            raise HTTPException(
                status_code=404,
                detail="Student not found.",
            )

    result = predict_student(features)

    # Do not save unsuccessful predictions.
    if not result.get("ok"):
        return result

    if student_id is not None:
        details_payload = json.dumps(
            {
                "flagged": result.get("flagged"),
                "alert_threshold": result.get("alert_threshold"),
                "drivers_up": result.get("drivers_up", []),
                "drivers_down": result.get("drivers_down", []),
                "warnings": result.get("warnings", []),
                "explanation": result.get("explanation", []),
            }
        )
        try:
            with get_connection() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO predictions
                        (student_id, risk_score, risk_level, model_version, prediction_type, details_json)
                    VALUES (?, ?, ?, ?, 'dropout', ?)
                    """,
                    (
                        student_id,
                        result["dropout_probability"],
                        result["risk_level"],
                        MODEL_VERSION,
                        details_payload,
                    ),
                )
                pred_id = cursor.lastrowid

                result["prediction_record"] = {
                    "id": pred_id,
                    "student_id": student_id,
                    "model_version": MODEL_VERSION,
                    "saved": True,
                }

            if result.get("risk_level") == "High" and student_row is not None:
                prob_pct = round(float(result["dropout_probability"]) * 100, 1)
                create_notification(
                    title="High dropout risk detected",
                    message=(
                        f"Student code {student_row['student_id']} scored {prob_pct}% "
                        f"(at or above {float(result['alert_threshold']) * 100:.0f}% threshold)."
                    ),
                    category="prediction",
                    severity="high",
                    source_key=f"high_risk_pred_{pred_id}",
                    setting_key="notify_high_risk",
                )

        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail="Prediction generated, but saving its history failed.",
            ) from exc

    return result


@router.post("/predictions/dropout/batch")
def predict_dropout_batch(rows: list[dict] = Body(...)):
    """Run dropout prediction across multiple complete 20-feature records without saving."""
    if not rows:
        raise HTTPException(status_code=422, detail="At least one record is required.")
    if len(rows) > 200:
        raise HTTPException(status_code=422, detail="Batch limit is 200 rows per request.")

    outputs = [
        {"row_index": idx + 1, **predict_student(row)}
        for idx, row in enumerate(rows)
    ]
    return {
        "total": len(outputs),
        "succeeded": sum(1 for o in outputs if o.get("ok")),
        "failed": sum(1 for o in outputs if not o.get("ok")),
        "items": outputs,
    }


def _history_where(
    student_id: int | None,
    risk_level: str | None,
    search: str | None,
) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []
    if student_id is not None:
        clauses.append("p.student_id = ?")
        params.append(student_id)
    if risk_level and risk_level.strip():
        clauses.append("p.risk_level = ?")
        params.append(risk_level.strip())
    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append("(s.student_name LIKE ? OR s.student_id LIKE ? OR p.model_version LIKE ?)")
        params.extend([term, term, term])
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


@router.get("/predictions/history")
def prediction_history(
    student_id: int | None = Query(default=None, gt=0),
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    limit: int | None = Query(default=None, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """Retrieve saved prediction history with optional filtering, sorting, and pagination."""
    sort_expr = ALLOWED_HISTORY_SORT.get(sort_by, "p.created_at")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"
    where_sql, params = _history_where(student_id, risk_level, search)

    try:
        with get_connection() as connection:
            total = connection.execute(
                f"""
                SELECT COUNT(*)
                FROM predictions p
                JOIN students s ON s.id = p.student_id
                {where_sql}
                """,
                params,
            ).fetchone()[0]

            limit_sql = ""
            query_params = list(params)
            if limit is not None:
                limit_sql = "LIMIT ? OFFSET ?"
                query_params.extend([limit, offset])

            rows = connection.execute(
                f"""
                SELECT p.id, p.student_id, s.student_name,
                       s.student_id AS student_code,
                       s.department,
                       p.risk_score, p.risk_level,
                       p.model_version, p.prediction_type,
                       p.details_json, p.created_at
                FROM predictions p
                JOIN students s ON s.id = p.student_id
                {where_sql}
                ORDER BY {sort_expr} {direction}, p.id DESC
                {limit_sql}
                """,
                query_params,
            ).fetchall()

        items = []
        for row in rows:
            d = dict(row)
            raw_details = d.pop("details_json", None)
            try:
                d["details"] = json.loads(raw_details) if raw_details else None
            except json.JSONDecodeError:
                d["details"] = None
            items.append(d)

        return {
            "items": items,
            "total": total,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve prediction history.",
        ) from exc


@router.get("/predictions/history/export")
def export_prediction_history(
    student_id: int | None = Query(default=None, gt=0),
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
):
    where_sql, params = _history_where(student_id, risk_level, search)
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT p.id, s.student_id AS student_code, s.student_name,
                   p.risk_score, p.risk_level, p.model_version, p.created_at
            FROM predictions p
            JOIN students s ON s.id = p.student_id
            {where_sql}
            ORDER BY p.created_at DESC, p.id DESC
            """,
            params,
        ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Prediction ID", "Student ID", "Student Name", "Probability %", "Risk Level", "Model Version", "Timestamp"]
    )
    for row in rows:
        prob = f"{row['risk_score'] * 100:.2f}%" if row["risk_score"] is not None else ""
        writer.writerow(
            [
                row["id"],
                _csv_safe(row["student_code"]),
                _csv_safe(row["student_name"]),
                prob,
                _csv_safe(row["risk_level"]),
                _csv_safe(row["model_version"]),
                _csv_safe(row["created_at"]),
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="edupredict_prediction_history.csv"'},
    )
