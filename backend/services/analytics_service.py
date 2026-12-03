import math
from typing import Any

import pandas as pd

from app.performance_analyzer import analyze_performance
from backend.database.connection import get_connection


def _json_safe_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert DataFrame rows to JSON-compliant dicts (NaN/Inf -> None)."""
    clean = df.astype(object).where(pd.notna(df), None)
    records = clean.to_dict(orient="records")
    for row in records:
        for key, value in list(row.items()):
            if isinstance(value, float) and not math.isfinite(value):
                row[key] = None
    return records


def _load_thresholds(connection) -> dict[str, float]:
    defaults = {
        "pass_percentage": 40.0,
        "weak_threshold": 50.0,
        "good_threshold": 75.0,
        "required_attendance": 75.0,
        "gpa_scale": 10.0,
    }
    rows = connection.execute(
        "SELECT setting_key, setting_value FROM app_settings WHERE setting_key IN (?, ?, ?, ?, ?)",
        tuple(defaults.keys()),
    ).fetchall()
    for r in rows:
        try:
            defaults[r["setting_key"]] = float(r["setting_value"])
        except (TypeError, ValueError):
            pass
    return defaults


def get_academic_summary(student_id: int) -> dict[str, Any]:
    """
    Retrieve a student's academic records, cohort benchmarks, and dropout risk history,
    and analyze them using the existing EduPredict performance analyzer.
    """
    with get_connection() as connection:
        student = connection.execute(
            "SELECT id, student_id, student_name, department, semester, email FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        if student is None:
            return {
                "ok": False,
                "error": "Student not found.",
            }

        thresholds = _load_thresholds(connection)

        records = connection.execute(
            """
            SELECT id, semester, subject, marks, max_marks, attendance, created_at
            FROM academic_records
            WHERE student_id = ?
            ORDER BY semester, subject, id
            """,
            (student_id,),
        ).fetchall()

        predictions = connection.execute(
            """
            SELECT id, risk_score, risk_level, model_version, created_at
            FROM predictions
            WHERE student_id = ?
              AND COALESCE(prediction_type, 'dropout') = 'dropout'
            ORDER BY created_at ASC, id ASC
            """,
            (student_id,),
        ).fetchall()

        # Real cohort average from database (same department if >=2 students, else all students)
        dept = student["department"]
        cohort_scope = "All students"
        cohort_rows = []
        if dept:
            cohort_rows = connection.execute(
                """
                SELECT ar.student_id,
                       AVG(CASE WHEN ar.max_marks > 0 THEN (ar.marks / ar.max_marks) * 100.0 END) AS avg_pct,
                       AVG(ar.attendance) AS avg_att
                FROM academic_records ar
                JOIN students s ON s.id = ar.student_id
                WHERE s.department = ? AND ar.max_marks > 0
                GROUP BY ar.student_id
                """,
                (dept,),
            ).fetchall()
            if len(cohort_rows) >= 2:
                cohort_scope = f"{dept} department"
            else:
                cohort_rows = []

        if not cohort_rows:
            cohort_rows = connection.execute(
                """
                SELECT ar.student_id,
                       AVG(CASE WHEN ar.max_marks > 0 THEN (ar.marks / ar.max_marks) * 100.0 END) AS avg_pct,
                       AVG(ar.attendance) AS avg_att
                FROM academic_records ar
                WHERE ar.max_marks > 0
                GROUP BY ar.student_id
                """
            ).fetchall()

    cohort_pcts = [float(r["avg_pct"]) for r in cohort_rows if r["avg_pct"] is not None]
    cohort_atts = [float(r["avg_att"]) for r in cohort_rows if r["avg_att"] is not None]
    cohort_comparison = {
        "scope": cohort_scope,
        "cohort_students": len(cohort_pcts),
        "cohort_average_percentage": round(sum(cohort_pcts) / len(cohort_pcts), 2) if cohort_pcts else None,
        "cohort_average_attendance": round(sum(cohort_atts) / len(cohort_atts), 2) if cohort_atts else None,
    }

    if not records:
        return {
            "ok": False,
            "student": dict(student),
            "risk_history": [dict(p) for p in predictions],
            "cohort_comparison": cohort_comparison,
            "error": "No academic records found for this student.",
        }

    missing_max_marks = [row["subject"] for row in records if row["max_marks"] is None]

    attendance_values = [
        float(row["attendance"]) for row in records if row["attendance"] is not None
    ]
    avg_attendance = (
        round(sum(attendance_values) / len(attendance_values), 2)
        if attendance_values
        else None
    )

    data = [
        {
            "Subject": row["subject"],
            "Marks Obtained": row["marks"],
            "Max Marks": row["max_marks"],
            "Semester": row["semester"],
        }
        for row in records
    ]

    dataframe = pd.DataFrame(data)
    result = analyze_performance(
        dataframe,
        pass_percentage=thresholds["pass_percentage"],
        weak_threshold=thresholds["weak_threshold"],
        good_threshold=thresholds["good_threshold"],
        gpa_scale=thresholds["gpa_scale"],
        attendance=avg_attendance,
        required_attendance=thresholds["required_attendance"],
    )

    clean_df = result.pop("clean_df", None)
    if clean_df is not None:
        result["subject_details"] = _json_safe_records(clean_df)

    semester_summary = result.get("semester_summary")
    if semester_summary is not None:
        result["semester_summary"] = _json_safe_records(semester_summary)

    result["student"] = dict(student)
    result["records_found"] = len(records)
    result["raw_records"] = [dict(row) for row in records]
    result["risk_history"] = [dict(p) for p in predictions]
    result["cohort_comparison"] = cohort_comparison

    if missing_max_marks:
        result["missing_max_marks"] = missing_max_marks

    return result
