import csv
import io
from sqlite3 import IntegrityError

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from backend.database.connection import get_connection
from backend.schemas.student import StudentCreate, StudentUpdate
from backend.services.notification_service import create_notification

router = APIRouter(tags=["Students"])

ALLOWED_SORT_COLUMNS = {
    "id": "s.id",
    "student_id": "s.student_id",
    "student_name": "s.student_name",
    "department": "COALESCE(s.department, '')",
    "semester": "COALESCE(s.semester, 0)",
    "created_at": "s.created_at",
    "risk_score": "COALESCE(lp.risk_score, -1)",
}


def _csv_safe(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _build_student_filters(
    search: str | None,
    department: str | None,
    semester: int | None,
) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []

    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append(
            "(s.student_id LIKE ? OR s.student_name LIKE ? OR COALESCE(s.email, '') LIKE ? OR COALESCE(s.department, '') LIKE ?)"
        )
        params.extend([term, term, term, term])

    if department and department.strip():
        clauses.append("s.department = ?")
        params.append(department.strip())

    if semester is not None:
        clauses.append("s.semester = ?")
        params.append(semester)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


@router.get("/students")
def get_students(
    search: str | None = Query(default=None, max_length=100),
    department: str | None = Query(default=None, max_length=120),
    semester: int | None = Query(default=None, ge=1, le=12),
    sort_by: str = Query(default="id"),
    sort_dir: str = Query(default="desc"),
    limit: int | None = Query(default=None, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    sort_expr = ALLOWED_SORT_COLUMNS.get(sort_by, "s.id")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"
    where_sql, params = _build_student_filters(search, department, semester)

    base_join = """
        FROM students s
        LEFT JOIN (
            SELECT p.student_id, p.risk_score, p.risk_level, p.created_at AS last_predicted_at
            FROM predictions p
            INNER JOIN (
                SELECT student_id, MAX(id) AS latest_id
                FROM predictions
                WHERE COALESCE(prediction_type, 'dropout') = 'dropout'
                GROUP BY student_id
            ) latest ON p.id = latest.latest_id
        ) lp ON lp.student_id = s.id
    """

    try:
        with get_connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) {base_join} {where_sql}",
                params,
            ).fetchone()[0]

            limit_sql = ""
            query_params = list(params)
            if limit is not None:
                limit_sql = "LIMIT ? OFFSET ?"
                query_params.extend([limit, offset])

            rows = connection.execute(
                f"""
                SELECT s.id, s.student_id, s.student_name, s.department,
                       s.semester, s.email, s.created_at,
                       lp.risk_score AS latest_risk_score,
                       lp.risk_level AS latest_risk_level,
                       lp.last_predicted_at,
                       (SELECT COUNT(*) FROM academic_records ar WHERE ar.student_id = s.id) AS records_count,
                       (SELECT COUNT(*) FROM predictions pr WHERE pr.student_id = s.id) AS predictions_count
                {base_join}
                {where_sql}
                ORDER BY {sort_expr} {direction}, s.id DESC
                {limit_sql}
                """,
                query_params,
            ).fetchall()

            departments = [
                r["department"]
                for r in connection.execute(
                    "SELECT DISTINCT department FROM students WHERE department IS NOT NULL AND TRIM(department) != '' ORDER BY department"
                ).fetchall()
            ]

        return {
            "items": [dict(row) for row in rows],
            "total": total,
            "departments": departments,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve students.",
        ) from exc


@router.get("/students/export")
def export_students_csv(
    search: str | None = Query(default=None, max_length=100),
    department: str | None = Query(default=None, max_length=120),
    semester: int | None = Query(default=None, ge=1, le=12),
):
    where_sql, params = _build_student_filters(search, department, semester)
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT s.id, s.student_id, s.student_name, s.department,
                   s.semester, s.email, s.created_at,
                   lp.risk_level AS latest_risk_level,
                   lp.risk_score AS latest_risk_score
            FROM students s
            LEFT JOIN (
                SELECT p.student_id, p.risk_score, p.risk_level
                FROM predictions p
                INNER JOIN (
                    SELECT student_id, MAX(id) AS latest_id
                    FROM predictions
                    WHERE COALESCE(prediction_type, 'dropout') = 'dropout'
                    GROUP BY student_id
                ) latest ON p.id = latest.latest_id
            ) lp ON lp.student_id = s.id
            {where_sql}
            ORDER BY s.id DESC
            """,
            params,
        ).fetchall()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "ID",
            "Student ID",
            "Student Name",
            "Department",
            "Semester",
            "Email",
            "Latest Risk Level",
            "Latest Dropout Probability",
            "Registered At",
        ]
    )
    for row in rows:
        prob = (
            f"{row['latest_risk_score'] * 100:.2f}%"
            if row["latest_risk_score"] is not None
            else ""
        )
        writer.writerow(
            [
                row["id"],
                _csv_safe(row["student_id"]),
                _csv_safe(row["student_name"]),
                _csv_safe(row["department"]),
                row["semester"] if row["semester"] is not None else "",
                _csv_safe(row["email"]),
                _csv_safe(row["latest_risk_level"] or "Not assessed"),
                prob,
                _csv_safe(row["created_at"]),
            ]
        )

    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="edupredict_students.csv"'},
    )


@router.delete("/students")
def delete_all_students():
    """Delete all registered students (cascading academic records, predictions, and recommendations)."""
    with get_connection() as connection:
        count = int(connection.execute("SELECT COUNT(*) FROM students").fetchone()[0])
        connection.execute("DELETE FROM students")

    return {
        "message": f"Deleted {count} student record(s) successfully.",
        "deleted_count": count,
    }


@router.get("/students/{student_id}")
def get_student_detail(student_id: int):
    if student_id < 1:
        raise HTTPException(status_code=400, detail="Student ID must be positive.")

    with get_connection() as connection:
        student = connection.execute(
            """
            SELECT id, student_id, student_name, department, semester, email, created_at
            FROM students WHERE id = ?
            """,
            (student_id,),
        ).fetchone()

        if student is None:
            raise HTTPException(status_code=404, detail="Student not found.")

        records = connection.execute(
            """
            SELECT id, semester, subject, marks, max_marks, attendance, created_at
            FROM academic_records
            WHERE student_id = ?
            ORDER BY semester ASC, subject ASC, id ASC
            """,
            (student_id,),
        ).fetchall()

        predictions = connection.execute(
            """
            SELECT id, risk_score, risk_level, model_version, prediction_type, created_at
            FROM predictions
            WHERE student_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (student_id,),
        ).fetchall()

    return {
        "student": dict(student),
        "academic_records": [dict(r) for r in records],
        "predictions": [dict(p) for p in predictions],
        "latest_prediction": dict(predictions[0]) if predictions else None,
    }


@router.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(student: StudentCreate):
    student_data = student.model_dump()
    student_data["student_id"] = student_data["student_id"].strip()
    student_data["student_name"] = student_data["student_name"].strip()

    if not student_data["student_id"] or not student_data["student_name"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Student ID and student name cannot be empty.",
        )

    if student_data["department"] is not None:
        student_data["department"] = student_data["department"].strip() or None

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
                    student_data["email"],
                ),
            )

            student_record = connection.execute(
                """
                SELECT id, student_id, student_name, department,
                       semester, email, created_at
                FROM students
                WHERE id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()

        record_dict = dict(student_record)
        create_notification(
            title="New student registered",
            message=f"Registered student code {record_dict['student_id']} ({record_dict['department'] or 'General'}).",
            category="student",
            severity="info",
            source_key=f"student_created_{record_dict['id']}",
            setting_key="notify_registrations",
        )

        return {
            "message": "Student registered successfully.",
            "student": record_dict,
        }

    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this student ID already exists.",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to register student.",
        ) from exc


@router.put("/students/{student_id}")
def update_student(student_id: int, payload: StudentUpdate):
    if student_id < 1:
        raise HTTPException(status_code=400, detail="Student ID must be positive.")

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="No fields provided to update.")

    if "student_id" in updates and updates["student_id"] is not None:
        updates["student_id"] = updates["student_id"].strip()
        if not updates["student_id"]:
            raise HTTPException(status_code=422, detail="Student ID cannot be empty.")

    if "student_name" in updates and updates["student_name"] is not None:
        updates["student_name"] = updates["student_name"].strip()
        if not updates["student_name"]:
            raise HTTPException(status_code=422, detail="Student name cannot be empty.")

    if "department" in updates and updates["department"] is not None:
        updates["department"] = updates["department"].strip() or None

    try:
        with get_connection() as connection:
            existing = connection.execute(
                "SELECT id FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail="Student not found.")

            set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
            values = list(updates.values()) + [student_id]
            connection.execute(
                f"UPDATE students SET {set_clause} WHERE id = ?",
                values,
            )

            updated = connection.execute(
                """
                SELECT id, student_id, student_name, department,
                       semester, email, created_at
                FROM students WHERE id = ?
                """,
                (student_id,),
            ).fetchone()

        return {
            "message": "Student updated successfully.",
            "student": dict(updated),
        }

    except HTTPException:
        raise
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another student already uses this student ID.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update student.",
        ) from exc


@router.delete("/students/{student_id}")
def delete_student(student_id: int):
    if student_id < 1:
        raise HTTPException(status_code=400, detail="Student ID must be positive.")

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id, student_id FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Student not found.")

        connection.execute("DELETE FROM students WHERE id = ?", (student_id,))

    return {
        "message": "Student deleted successfully.",
        "deleted_id": student_id,
    }
