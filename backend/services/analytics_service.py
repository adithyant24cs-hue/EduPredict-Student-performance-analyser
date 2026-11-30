
import pandas as pd

from app.performance_analyzer import analyze_performance
from backend.database.connection import get_connection


def get_academic_summary(student_id: int):
    """
    Retrieve a student's academic records and analyze them
    using the existing EduPredict performance analyzer.
    """

    with get_connection() as connection:
        student = connection.execute(
            "SELECT id, student_id, student_name FROM students WHERE id = ?",
            (student_id,)
        ).fetchone()

        if student is None:
            return {
                "ok": False,
                "error": "Student not found."
            }

        records = connection.execute(
            """
            SELECT semester, subject, marks, max_marks, attendance
            FROM academic_records
            WHERE student_id = ?
            ORDER BY semester, subject
            """,
            (student_id,)
        ).fetchall()

    if not records:
        return {
            "ok": False,
            "student": dict(student),
            "error": "No academic records found for this student."
        }

    missing_max_marks = [
        row["subject"] for row in records
        if row["max_marks"] is None
    ]

    data = [
        {
            "Subject": row["subject"],
            "Marks Obtained": row["marks"],
            "Max Marks": row["max_marks"],
            "Semester": row["semester"]
        }
        for row in records
    ]

    dataframe = pd.DataFrame(data)

    result = analyze_performance(dataframe)

    # Convert Pandas DataFrames into JSON-compatible records.
    clean_df = result.pop("clean_df", None)
    if clean_df is not None:
        result["subject_details"] = clean_df.to_dict(orient="records")

    semester_summary = result.get("semester_summary")
    if semester_summary is not None:
        result["semester_summary"] = semester_summary.to_dict(
            orient="records"
        )

    result["student"] = dict(student)
    result["records_found"] = len(records)

    if missing_max_marks:
        result["missing_max_marks"] = missing_max_marks

    return result
