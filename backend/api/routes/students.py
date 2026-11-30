
from fastapi import APIRouter, HTTPException, status
from sqlite3 import IntegrityError

from backend.database.connection import get_connection
from backend.schemas.student import StudentCreate

router = APIRouter(tags=["Students"])


@router.get("/students")
def get_students():
    try:
        with get_connection() as connection:
            rows = connection.execute(
                """
                SELECT id, student_id, student_name, department,
                       semester, email, created_at
                FROM students
                ORDER BY id DESC
                """
            ).fetchall()

        return {
            "items": [dict(row) for row in rows],
            "total": len(rows)
        }

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve students."
        ) from exc


@router.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(student: StudentCreate):
    student_data = student.model_dump()

    # Remove accidental whitespace from text fields.
    student_data["student_id"] = student_data["student_id"].strip()
    student_data["student_name"] = student_data["student_name"].strip()

    if not student_data["student_id"] or not student_data["student_name"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Student ID and student name cannot be empty."
        )

    if student_data["department"] is not None:
        student_data["department"] = student_data["department"].strip() or None

    if student_data["email"] is not None:
        student_data["email"] = student_data["email"].strip() or None

    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO students
                    (student_id, student_name, department, semester, email)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    student_data["student_id"],
                    student_data["student_name"],
                    student_data["department"],
                    student_data["semester"],
                    student_data["email"]
                )
            )

            student_record = connection.execute(
                """
                SELECT id, student_id, student_name, department,
                       semester, email, created_at
                FROM students
                WHERE id = ?
                """,
                (cursor.lastrowid,)
            ).fetchone()

        return {
            "message": "Student registered successfully.",
            "student": dict(student_record)
        }

    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this student ID already exists."
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to register student."
        ) from exc
