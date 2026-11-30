from fastapi import APIRouter, HTTPException, Query, status

from backend.database.connection import get_connection
from backend.schemas.academic import AcademicRecordCreate
from backend.services.analytics_service import get_academic_summary
from backend.services.recommendation_service import get_recommendations

router = APIRouter(tags=["Analytics"])


@router.get("/analytics/performance/{student_id}")
def get_student_performance(student_id: int):
    """
    Retrieve academic performance analysis for a student.
    student_id is the internal database ID.
    """
    if student_id < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student ID must be a positive integer.",
        )

    result = get_academic_summary(student_id)

    if result.get("error") == "Student not found.":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    return result


@router.post(
    "/analytics/records/{student_id}",
    status_code=status.HTTP_201_CREATED,
)
def create_academic_record(
    student_id: int,
    record: AcademicRecordCreate,
):
    """Store an academic record for an existing student."""
    if student_id < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student ID must be a positive integer.",
        )

    subject = record.subject.strip()
    if not subject:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Subject cannot be empty.",
        )

    try:
        with get_connection() as connection:
            student = connection.execute(
                "SELECT id FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()

            if student is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Student not found.",
                )

            cursor = connection.execute(
                """
                INSERT INTO academic_records
                    (student_id, semester, subject, marks, max_marks, attendance)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    record.semester,
                    subject,
                    record.marks,
                    record.max_marks,
                    record.attendance,
                ),
            )

            saved_record = connection.execute(
                """
                SELECT id, student_id, semester, subject,
                       marks, max_marks, attendance, created_at
                FROM academic_records
                WHERE id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()

        return {
            "message": "Academic record saved successfully.",
            "record": dict(saved_record),
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save academic record.",
        ) from exc


@router.delete("/analytics/records/{record_id}")
def delete_academic_record(record_id: int):
    if record_id < 1:
        raise HTTPException(status_code=400, detail="Record ID must be positive.")

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id FROM academic_records WHERE id = ?",
            (record_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Academic record not found.")
        connection.execute("DELETE FROM academic_records WHERE id = ?", (record_id,))

    return {"message": "Academic record deleted.", "deleted_id": record_id}


@router.get("/recommendations/{student_id}")
def get_student_recommendations(
    student_id: int,
    hours_per_week: float = Query(default=15.0, gt=0, le=80),
):
    """Generate academic recommendations and a weekly study plan."""
    if student_id < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student ID must be a positive integer.",
        )

    result = get_recommendations(
        student_id,
        hours_per_week=hours_per_week,
    )

    if result.get("error") == "Student not found.":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )

    return result
