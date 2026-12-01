import base64
import io
import json
import math
import re
import uuid
from pathlib import Path
from typing import Any

import pandas as pd
import pymupdf
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

from app.pdf_extractor import (
    INFO_FIELDS,
    INFO_LABELS,
    MAX_FILE_MB,
    SUBJECT_COLUMNS,
    clean_subjects_df,
    extract_from_pdf,
    ocr_available,
    validate_extraction,
)
from app.predictor import get_required_features
from backend.core.config import MAX_UPLOAD_MB, ensure_data_directory, get_uploads_dir
from backend.database.connection import get_connection
from backend.services.notification_service import create_notification
from backend.services.prediction_service import MODEL, predict_student

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_filename(filename: str) -> str:
    base = Path(filename or "document.pdf").name
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned or "document.pdf"


def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and (math.isnan(value) or not math.isfinite(value)):
        return None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _resolve_upload_path(stored_name: str) -> Path:
    uploads_dir = get_uploads_dir().resolve()
    candidate = (uploads_dir / stored_name).resolve()
    if candidate.parent != uploads_dir:
        raise ValueError("Invalid upload file path.")
    return candidate


def render_pdf_previews(file_bytes: bytes, max_pages: int = 3) -> list[dict[str, Any]]:
    previews: list[dict[str, Any]] = []
    try:
        with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
            if doc.needs_pass:
                return previews
            for idx in range(min(max_pages, len(doc))):
                pix = doc[idx].get_pixmap(dpi=110)
                img_b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
                previews.append(
                    {
                        "page": idx + 1,
                        "width": pix.width,
                        "height": pix.height,
                        "image_data_url": f"data:image/png;base64,{img_b64}",
                    }
                )
    except Exception:
        return []
    return previews


def _build_quality_report(info: dict, subjects: pd.DataFrame, issues: list[dict], method: str, pages: int) -> dict[str, Any]:
    detected_fields = [
        {"key": k, "label": INFO_LABELS.get(k, k), "present": info.get(k) is not None, "value": info.get(k)}
        for k in INFO_FIELDS
    ]
    missing_fields = [f["label"] for f in detected_fields if not f["present"]]

    col_profiles = []
    duplicate_count = 0
    if not subjects.empty:
        for col in SUBJECT_COLUMNS:
            series = subjects[col]
            missing_cnt = int(series.isna().sum())
            dtype = "numeric" if col in ("Semester", "Marks Obtained", "Max Marks") else "text"
            col_profiles.append(
                {
                    "column": col,
                    "detected_type": dtype,
                    "non_null": int(len(series) - missing_cnt),
                    "missing": missing_cnt,
                }
            )
        dups = subjects.duplicated(subset=["Semester", "Subject"], keep=False) & subjects["Subject"].notna()
        duplicate_count = int(dups.sum())

    required_dropout_cols = get_required_features(MODEL) if MODEL is not None else []
    extracted_cols = set(SUBJECT_COLUMNS) | set(INFO_FIELDS)
    dropout_compatible = bool(required_dropout_cols) and all(
        col in extracted_cols for col in required_dropout_cols
    )

    return {
        "extraction_method": method,
        "pages": pages,
        "ocr_engine_available": ocr_available(),
        "total_rows": int(len(subjects)),
        "detected_fields_count": sum(1 for f in detected_fields if f["present"]),
        "missing_fields_count": len(missing_fields),
        "missing_fields": missing_fields,
        "detected_fields": detected_fields,
        "column_profiles": col_profiles,
        "duplicate_rows_count": duplicate_count,
        "error_count": sum(1 for i in issues if i["level"] == "error"),
        "warning_count": sum(1 for i in issues if i["level"] == "warning"),
        "issues": issues,
        "dropout_model_compatible": dropout_compatible,
        "compatibility_note": (
            "Marksheet subject rows can be imported to Student Analytics. "
            "Dropout prediction requires the 20-feature enrollment/sem1 schema."
        ),
    }


def analyze_uploaded_pdf(
    file_bytes: bytes,
    filename: str,
    use_ocr: bool = False,
) -> dict[str, Any]:
    ensure_data_directory()
    safe_name = _safe_filename(filename)
    max_mb = min(MAX_UPLOAD_MB, MAX_FILE_MB)

    if not safe_name.lower().endswith(".pdf"):
        return {
            "ok": False,
            "errors": ["Only .pdf files are accepted."],
        }

    if len(file_bytes) > max_mb * 1024 * 1024:
        return {
            "ok": False,
            "errors": [f"File exceeds the {max_mb} MB upload limit."],
        }

    result = extract_from_pdf(file_bytes, filename=safe_name, use_ocr=use_ocr)
    issues = validate_extraction(result.info, result.subjects) if result.ok else []

    stored_filename = f"{uuid.uuid4().hex[:12]}_{safe_name}"
    stored_path = _resolve_upload_path(stored_filename)
    if result.ok:
        stored_path.write_bytes(file_bytes)

    subjects_records = (
        _json_safe(result.subjects.astype(object).where(pd.notna(result.subjects), None).to_dict(orient="records"))
        if not result.subjects.empty
        else []
    )
    quality_report = _build_quality_report(
        result.info,
        result.subjects,
        issues,
        result.method,
        result.pages,
    )

    summary_payload = _json_safe(
        {
            "stored_filename": stored_filename if result.ok else None,
            "original_filename": safe_name,
            "info": result.info,
            "subjects": subjects_records,
            "semester_gpas": result.semester_gpas,
            "warnings": result.warnings,
            "errors": result.errors,
            "quality_report": quality_report,
        }
    )

    status_label = "extracted" if result.ok else "failed"
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO uploaded_documents
                (filename, processing_status, file_size, mime_type, extraction_method, records_extracted, summary_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                safe_name,
                status_label,
                len(file_bytes),
                "application/pdf",
                result.method,
                len(subjects_records),
                json.dumps(summary_payload),
            ),
        )
        doc_id = cursor.lastrowid

    if result.ok:
        create_notification(
            title="PDF marksheet extracted",
            message=f"Extracted {len(subjects_records)} subject row(s) from {safe_name} ({result.method}).",
            category="import",
            severity="info",
            source_key=f"pdf_ok_{doc_id}",
            setting_key="notify_imports",
        )
    else:
        create_notification(
            title="PDF extraction failed",
            message=f"Could not extract {safe_name}: {result.errors[0] if result.errors else 'Invalid PDF'}",
            category="import",
            severity="warning",
            source_key=f"pdf_err_{doc_id}",
            setting_key="notify_imports",
        )

    previews = render_pdf_previews(file_bytes) if result.ok else []

    return _json_safe(
        {
            "ok": result.ok,
            "document_id": doc_id,
            "filename": safe_name,
            "method": result.method,
            "pages": result.pages,
            "ocr_available": ocr_available(),
            "info": result.info,
            "subjects": subjects_records,
            "semester_gpas": result.semester_gpas,
            "warnings": result.warnings,
            "errors": result.errors,
            "quality_report": quality_report,
            "previews": previews,
            "raw_text_preview": result.raw_text[:2500] if result.raw_text else "",
        }
    )


def validate_edited_extraction(info: dict[str, Any], subjects: list[dict[str, Any]]) -> dict[str, Any]:
    df = clean_subjects_df(pd.DataFrame(subjects, columns=SUBJECT_COLUMNS) if subjects else None)
    issues = validate_extraction(info or {}, df)
    return {
        "ok": not any(i["level"] == "error" for i in issues),
        "issues": issues,
        "error_count": sum(1 for i in issues if i["level"] == "error"),
        "warning_count": sum(1 for i in issues if i["level"] == "warning"),
    }


def import_student_marksheet_with_connection(
    connection,
    document_id: int | None,
    target_student_db_id: int | None,
    create_new_student: bool,
    info: dict[str, Any],
    valid_rows: list[dict[str, Any]],
    attendance: float | None,
) -> dict[str, Any]:
    """Insert or update a student's academic records inside an active SQLite transaction."""
    student_row = None
    if target_student_db_id is not None:
        student_row = connection.execute(
            "SELECT id, student_id, student_name FROM students WHERE id = ?",
            (target_student_db_id,),
        ).fetchone()
        if student_row is None:
            return {"ok": False, "error": "Selected student was not found."}
    elif create_new_student:
        code = str(info.get("student_id") or "").strip()
        name = str(info.get("student_name") or "").strip()
        if not code or not name:
            return {
                "ok": False,
                "error": "Student ID and Student Name are required to register a new student.",
            }
        existing = connection.execute(
            "SELECT id, student_id, student_name FROM students WHERE student_id = ?",
            (code,),
        ).fetchone()
        if existing is not None:
            student_row = existing
        else:
            sem = info.get("semester")
            sem_int = int(float(sem)) if sem is not None and not pd.isna(sem) else None
            cur = connection.execute(
                """
                INSERT INTO students (student_id, student_name, department, semester)
                VALUES (?, ?, ?, ?)
                """,
                (code, name, info.get("course"), sem_int),
            )
            student_row = connection.execute(
                "SELECT id, student_id, student_name FROM students WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
    else:
        return {"ok": False, "error": "Select an existing student or enable creating a new student."}

    db_student_id = student_row["id"]
    inserted = 0
    for item in valid_rows:
        connection.execute(
            """
            INSERT INTO academic_records (student_id, semester, subject, marks, max_marks, attendance)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                db_student_id,
                item["semester"],
                item["subject"],
                item["marks"],
                item["max_marks"],
                attendance,
            ),
        )
        inserted += 1

    if document_id is not None:
        connection.execute(
            "UPDATE uploaded_documents SET processing_status = ? WHERE id = ?",
            ("imported", document_id),
        )
    return {"ok": True, "student": dict(student_row), "inserted": inserted}


def import_extracted_records(
    document_id: int | None,
    target_student_db_id: int | None,
    create_new_student: bool,
    info: dict[str, Any],
    subjects: list[dict[str, Any]],
) -> dict[str, Any]:
    df = clean_subjects_df(pd.DataFrame(subjects, columns=SUBJECT_COLUMNS) if subjects else None)
    if df.empty:
        return {"ok": False, "error": "At least one subject row is required to import."}

    issues = validate_extraction(info or {}, df)
    blocking_errors = [i["message"] for i in issues if i["level"] == "error"]
    if blocking_errors:
        return {
            "ok": False,
            "error": "Please resolve validation errors before importing.",
            "issues": issues,
        }

    # Ensure rows with missing marks/max_marks are not silently fabricated
    valid_rows = []
    skipped_rows = []
    for idx, row in df.iterrows():
        subj = str(row["Subject"] or "").strip()
        marks = row["Marks Obtained"]
        max_marks = row["Max Marks"]
        if not subj or pd.isna(marks) or pd.isna(max_marks):
            skipped_rows.append(f"Row {idx + 1} ({subj or 'unnamed'})")
            continue
        sem_val = row["Semester"] if not pd.isna(row["Semester"]) else info.get("semester") or 1
        valid_rows.append(
            {
                "semester": int(float(sem_val)),
                "subject": subj,
                "marks": float(marks),
                "max_marks": float(max_marks),
            }
        )

    if not valid_rows:
        return {
            "ok": False,
            "error": "No rows have both Marks Obtained and Max Marks filled in. Missing max marks are never assumed.",
        }

    attendance_val = info.get("attendance")
    attendance = float(attendance_val) if attendance_val is not None and not pd.isna(attendance_val) else None

    with get_connection() as connection:
        outcome = import_student_marksheet_with_connection(
            connection=connection,
            document_id=document_id,
            target_student_db_id=target_student_db_id,
            create_new_student=create_new_student,
            info=info,
            valid_rows=valid_rows,
            attendance=attendance,
        )
        if not outcome.get("ok"):
            return outcome
        student_row = outcome["student"]
        inserted = outcome["inserted"]
        db_student_id = student_row["id"]

    create_notification(
        title="Academic records imported from PDF",
        message=f"Imported {inserted} subject record(s) for {student_row['student_id']}.",
        category="import",
        severity="info",
        source_key=f"pdf_import_{document_id or db_student_id}_{inserted}",
        setting_key="notify_imports",
    )

    return {
        "ok": True,
        "student": dict(student_row),
        "imported_count": inserted,
        "skipped_rows": skipped_rows,
    }


def batch_predict_from_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    if MODEL is None:
        return {"ok": False, "error": "Dropout prediction model is unavailable."}
    required = get_required_features(MODEL)
    if not records:
        return {"ok": False, "error": "No records supplied for batch prediction."}

    first_keys = set(records[0].keys())
    missing_cols = [col for col in required if col not in first_keys]
    if missing_cols:
        return {
            "ok": False,
            "compatible": False,
            "error": (
                f"Records are incompatible with the 20-feature dropout model. "
                f"Missing {len(missing_cols)} required column(s): {', '.join(missing_cols[:6])}"
                + ("..." if len(missing_cols) > 6 else "")
            ),
            "missing_columns": missing_cols,
        }

    results = []
    for idx, row in enumerate(records):
        pred = predict_student(row)
        results.append({"row_index": idx + 1, **pred})
    return {
        "ok": True,
        "compatible": True,
        "total": len(results),
        "succeeded": sum(1 for r in results if r.get("ok")),
        "results": results,
    }


def build_extraction_analysis_pdf(doc_row: dict[str, Any]) -> bytes:
    summary = json.loads(doc_row.get("summary_json") or "{}")
    qr = summary.get("quality_report", {})
    info = summary.get("info", {})

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="EduPredict PDF Extraction Report")
    styles = getSampleStyleSheet()
    story = [
        Paragraph("EduPredict — PDF Intelligence Quality Report", styles["Title"]),
        Spacer(1, 8),
        Paragraph(f"Document: {doc_row.get('filename', 'Unknown')}", styles["Normal"]),
        Paragraph(f"Status: {doc_row.get('processing_status', 'unknown')} | Method: {doc_row.get('extraction_method', 'none')} | Pages: {qr.get('pages', 0)}", styles["Normal"]),
        Spacer(1, 10),
        Paragraph("Detected Student Metadata", styles["Heading2"]),
    ]

    info_rows = [["Field", "Value"]]
    for k in INFO_FIELDS:
        val = info.get(k)
        info_rows.append([INFO_LABELS.get(k, k), str(val) if val is not None else "Not found"])
    t_info = Table(info_rows, colWidths=[180, 280])
    t_info.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.extend([t_info, Spacer(1, 12), Paragraph("Extracted Subjects", styles["Heading2"])])

    subjects = summary.get("subjects", [])
    if subjects:
        subj_rows = [["Sem", "Subject", "Marks", "Max", "Check"]]
        for s in subjects[:40]:
            subj_rows.append(
                [
                    str(s.get("Semester") or ""),
                    str(s.get("Subject") or "")[:36],
                    str(s.get("Marks Obtained") if s.get("Marks Obtained") is not None else ""),
                    str(s.get("Max Marks") if s.get("Max Marks") is not None else ""),
                    str(s.get("Check") or "")[:24],
                ]
            )
        t_subj = Table(subj_rows, colWidths=[40, 190, 55, 55, 120])
        t_subj.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t_subj)
    else:
        story.append(Paragraph("No subject rows extracted.", styles["Normal"]))

    issues = qr.get("issues", [])
    story.extend([Spacer(1, 12), Paragraph("Data Quality Findings", styles["Heading2"])])
    if issues:
        for issue in issues:
            story.append(Paragraph(f"[{issue['level'].upper()}] {issue['message']}", styles["Normal"]))
    else:
        story.append(Paragraph("No validation errors or warnings.", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()
