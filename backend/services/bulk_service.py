"""
Unified Bulk Upload & Batch Analysis Service for EduPredict.

Shared across:
  - pdf_intelligence   (multi-student PDFs, multi-file PDFs, Excel/CSV marksheets)
  - dropout_prediction (20-feature enrollment/sem1 batch scoring)
  - academic_prediction (UCI G3 cohort forecasting & marksheet academic evaluation)
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import shutil
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import openpyxl
import pandas as pd
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.pdf_extractor import (
    INFO_FIELDS,
    SUBJECT_COLUMNS,
    clean_subjects_df,
    extract_multi_student_pdf,
    validate_extraction,
)
from backend.core.config import (
    BULK_CHUNK_SIZE,
    BULK_MAX_FILE_MB,
    BULK_MAX_FILES_PER_UPLOAD,
    BULK_MAX_PDF_PAGES,
    BULK_MAX_ROWS,
    TEMPLATES_DIR,
    ensure_data_directory,
    get_batch_uploads_dir,
    get_datasets_dir,
)
from backend.core.logging_config import configure_logging
from backend.database.connection import get_connection
from backend.services.academic_prediction_service import (
    analyze_academic_marksheet_record,
    get_academic_schema,
    predict_academic_performance,
    validate_academic_schema_compatibility,
)
from backend.services.notification_service import create_notification
from backend.services.pdf_service import import_student_marksheet_with_connection
from backend.services.prediction_service import (
    MODEL_VERSION,
    get_prediction_features,
    predict_student,
    validate_dropout_schema_compatibility,
)

logger = configure_logging()

VALID_MODULES = {"pdf_intelligence", "dropout_prediction", "academic_prediction"}
SUPPORTED_EXTENSIONS = {".pdf", ".csv", ".xlsx", ".xls"}
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_PREVIEW_ROWS = 50

_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="edupredict-bulk")
_JOB_LOCK = threading.Lock()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _safe_filename(name: str) -> str:
    base = Path(name or "upload").name
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned or "upload"


def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and (math.isnan(value) or not math.isfinite(value)):
        return None
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return str(value)
    return value


def _csv_safe(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _normalize_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(name or "").strip().lower())


def _batch_temp_dir(batch_uid: str) -> Path:
    safe_uid = re.sub(r"[^A-Za-z0-9_-]", "", batch_uid)
    base = get_batch_uploads_dir().resolve()
    target = (base / safe_uid).resolve()
    if target.parent != base:
        raise ValueError("Invalid batch directory path.")
    return target


def cleanup_batch_temp_files(batch_uid: str) -> None:
    try:
        folder = _batch_temp_dir(batch_uid)
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Security & file validation
# ---------------------------------------------------------------------------
def validate_uploaded_file_bytes(filename: str, file_bytes: bytes) -> tuple[bool, str, str]:
    """Validate extension, size limit, and magic bytes. Returns (ok, ext, error_msg)."""
    safe = _safe_filename(filename)
    ext = Path(safe).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return False, ext, f"{safe}: unsupported extension '{ext}'. Use .pdf, .xlsx, .xls, or .csv."
    if not file_bytes:
        return False, ext, f"{safe}: uploaded file is empty (0 bytes)."
    max_bytes = BULK_MAX_FILE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        return False, ext, f"{safe}: exceeds the {BULK_MAX_FILE_MB} MB bulk file limit."

    head = file_bytes[:16]
    if ext == ".pdf":
        if b"%PDF" not in file_bytes[:1024]:
            return False, ext, f"{safe}: file signature does not match a valid PDF (%PDF)."
    elif ext == ".xlsx":
        if not head.startswith(b"PK\x03\x04"):
            return False, ext, f"{safe}: invalid .xlsx archive signature."
    elif ext == ".xls":
        # Support either OLE2 binary .xls or tab/HTML legacy exports carefully? Reject executables/ZIP spoofed.
        ole_magic = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        if not head.startswith(ole_magic) and b"<table" not in file_bytes[:2048].lower():
            return False, ext, f"{safe}: invalid .xls file signature."
    elif ext == ".csv":
        if b"\x00" in file_bytes[:4096]:
            return False, ext, f"{safe}: binary bytes detected inside CSV upload."
        try:
            file_bytes[:4096].decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                file_bytes[:4096].decode("latin-1")
            except UnicodeDecodeError:
                return False, ext, f"{safe}: CSV text encoding could not be decoded."

    return True, ext, ""


# ---------------------------------------------------------------------------
# Tabular readers & auto-column mapping
# ---------------------------------------------------------------------------
def _read_tabular_bytes(file_bytes: bytes, ext: str, max_rows: int = BULK_MAX_ROWS) -> tuple[pd.DataFrame, bool]:
    """Read CSV/Excel bytes with row-limit check. Returns (df, truncated)."""
    if ext == ".csv":
        sample_line = file_bytes[:4096].decode("utf-8-sig", errors="replace").splitlines()[0] if file_bytes else ""
        sep = ";" if sample_line.count(";") > sample_line.count(",") else ","
        chunks = []
        total = 0
        truncated = False
        reader = pd.read_csv(
            io.BytesIO(file_bytes),
            sep=sep,
            encoding="utf-8-sig",
            chunksize=min(2000, max_rows + 1),
        )
        for chunk in reader:
            remaining = max_rows - total
            if remaining <= 0:
                truncated = True
                break
            if len(chunk) > remaining:
                chunks.append(chunk.iloc[:remaining])
                truncated = True
                break
            chunks.append(chunk)
            total += len(chunk)
        df = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    else:
        df = pd.read_excel(io.BytesIO(file_bytes), nrows=max_rows + 1)
        truncated = len(df) > max_rows
        if truncated:
            df = df.iloc[:max_rows].copy()

    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all").reset_index(drop=True)
    return df, truncated


def _target_fields_for_module(
    module: str,
    academic_subject: str = "math",
    academic_feature_set: str = "early",
) -> dict[str, Any]:
    id_fields = ["student_id", "student_name", "department", "semester"]
    if module == "pdf_intelligence":
        expected = [
            "student_id",
            "student_name",
            "course",
            "semester",
            "subject",
            "code",
            "marks_obtained",
            "max_marks",
            "grade",
            "result",
            "attendance",
            "sgpa",
            "cgpa",
            "percentage",
            "backlogs",
        ]
        return {
            "identifier_fields": ["student_id", "student_name"],
            "required_model_fields": ["subject", "marks_obtained", "max_marks"],
            "all_target_fields": expected,
            "model_version": "marksheet-extractor-1.0",
        }
    if module == "dropout_prediction":
        schema = get_prediction_features()
        req = schema.get("required_features", []) if schema.get("ok") else []
        return {
            "identifier_fields": id_fields,
            "required_model_fields": req,
            "all_target_fields": id_fields + req,
            "model_version": MODEL_VERSION,
        }
    if module == "academic_prediction":
        acad_schema = get_academic_schema()
        spec = (
            acad_schema.get("tracks", {})
            .get(academic_subject, {})
            .get("feature_sets", {})
            .get(academic_feature_set, {})
        )
        req = list(spec.get("features", []))
        marksheet_fields = ["subject", "marks_obtained", "max_marks", "percentage", "grade", "attendance", "sgpa"]
        return {
            "identifier_fields": id_fields,
            "required_model_fields": req,
            "marksheet_fields": marksheet_fields,
            "all_target_fields": list(dict.fromkeys(id_fields + req + marksheet_fields)),
            "model_version": f"uci-{academic_subject}-{academic_feature_set}",
        }
    raise ValueError(f"Unsupported bulk module '{module}'.")


_FIELD_SYNONYMS: dict[str, list[str]] = {
    "student_id": ["studentid", "usn", "rollno", "rollnumber", "regno", "registrationno", "enrollmentno", "id", "studentcode"],
    "student_name": ["studentname", "name", "fullname", "learnername"],
    "department": ["department", "dept", "branch", "program", "programme", "course"],
    "course": ["course", "programme", "program", "branch", "department", "dept"],
    "semester": ["semester", "sem"],
    "subject": ["subject", "subjectname", "coursename", "paper", "papertitle"],
    "code": ["code", "subjectcode", "coursecode"],
    "marks_obtained": ["marksobtained", "marks", "obtained", "score", "totalmarks", "securedmarks"],
    "max_marks": ["maxmarks", "maximummarks", "max", "outof", "fullmarks"],
    "grade": ["grade", "lettergrade"],
    "result": ["result", "status", "passfail"],
    "attendance": ["attendance", "attendancepct", "attendancepercentage"],
    "sgpa": ["sgpa", "gpa"],
    "cgpa": ["cgpa"],
    "percentage": ["percentage", "overallpercentage", "pct", "percent"],
    "backlogs": ["backlogs", "arrears"],
}


def auto_detect_column_mapping(source_columns: list[str], target_fields: list[str]) -> dict[str, str]:
    """Map canonical target field -> detected source column header, preferring exact case matches."""
    source_set = set(source_columns)
    norm_to_src: dict[str, str] = {}
    for col in source_columns:
        norm = _normalize_col(col)
        if norm and norm not in norm_to_src:
            norm_to_src[norm] = col

    mapping: dict[str, str] = {}
    used_sources: set[str] = set()

    # Pass 1: exact case-sensitive matches win (e.g. 'Course' feature vs lowercase 'course' metadata)
    for field in target_fields:
        if field in source_set and field not in used_sources:
            mapping[field] = field
            used_sources.add(field)

    # Pass 2: normalized and synonym fallbacks for remaining unmapped target fields
    for field in target_fields:
        if field in mapping:
            continue
        norm_field = _normalize_col(field)
        if norm_field in norm_to_src and norm_to_src[norm_field] not in used_sources:
            src = norm_to_src[norm_field]
            mapping[field] = src
            used_sources.add(src)
            continue
        for alias in _FIELD_SYNONYMS.get(field, []):
            if alias in norm_to_src and norm_to_src[alias] not in used_sources:
                src = norm_to_src[alias]
                mapping[field] = src
                used_sources.add(src)
                break
    return mapping


def _apply_mapping_to_row(raw_row: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    mapped: dict[str, Any] = {}
    # Start with mapped canonical fields
    for target_field, src_col in mapping.items():
        if src_col and src_col in raw_row:
            mapped[target_field] = raw_row[src_col]
    # Also preserve exact matching raw keys for unmapped columns so nested structures (like PDF subjects) survive
    for k, v in raw_row.items():
        if k not in mapped and v is not None:
            mapped[k] = v
    return mapped


# ---------------------------------------------------------------------------
# Record normalization & validation per module
# ---------------------------------------------------------------------------
def _clean_cell_val(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, float) and (math.isnan(val) or not math.isfinite(val)):
        return None
    if hasattr(val, "item"):
        val = val.item()
    if isinstance(val, str):
        s = val.strip()
        return None if s == "" or s.lower() == "nan" else s
    return val


def _validate_single_staged_item(
    module: str,
    raw_record: dict[str, Any],
    mapping: dict[str, str],
    academic_subject: str,
    academic_feature_set: str,
    academic_mode: str,
    seen_keys: set[str],
    existing_db_codes: set[str],
) -> tuple[str, str | None, str | None, dict[str, Any], str | None]:
    """
    Validate one staged student/marksheet item.
    Returns (status, student_code, student_name, normalized_data, error_message).
    """
    mapped = _apply_mapping_to_row(raw_record, mapping)
    code = _clean_cell_val(mapped.get("student_id"))
    name = _clean_cell_val(mapped.get("student_name"))
    student_code = str(code) if code is not None else None
    student_name = str(name) if name is not None else None

    dedup_key = (student_code or "").upper() or (f"NAME:{student_name.lower()}" if student_name else "")
    is_dup_in_batch = False
    if dedup_key:
        if dedup_key in seen_keys:
            is_dup_in_batch = True
        else:
            seen_keys.add(dedup_key)

    if module == "pdf_intelligence":
        if raw_record.get("_file_error"):
            return "failed", student_code, student_name, mapped, str(raw_record["_file_error"])

        info = dict(raw_record.get("info") or {})
        for key in INFO_FIELDS:
            if key in mapped and mapped[key] is not None:
                info[key] = _clean_cell_val(mapped[key])
        if student_code:
            info["student_id"] = student_code
        if student_name:
            info["student_name"] = student_name
        if mapped.get("course") or mapped.get("department"):
            info["course"] = _clean_cell_val(mapped.get("course") or mapped.get("department"))

        subjects_raw = raw_record.get("subjects")
        if not isinstance(subjects_raw, list):
            # Single flat Excel/CSV row mapped into marksheet subject
            subjects_raw = [
                {
                    "Semester": _clean_cell_val(mapped.get("semester") or info.get("semester") or 1),
                    "Code": _clean_cell_val(mapped.get("code")),
                    "Subject": _clean_cell_val(mapped.get("subject")),
                    "Marks Obtained": _clean_cell_val(mapped.get("marks_obtained")),
                    "Max Marks": _clean_cell_val(mapped.get("max_marks")),
                    "Grade": _clean_cell_val(mapped.get("grade")),
                    "Result": _clean_cell_val(mapped.get("result")),
                    "Check": "",
                }
            ]

        df = clean_subjects_df(pd.DataFrame(subjects_raw, columns=SUBJECT_COLUMNS) if subjects_raw else None)
        issues = validate_extraction(info, df)
        blocking = [i["message"] for i in issues if i["level"] == "error"]
        warnings = [i["message"] for i in issues if i["level"] == "warning"]

        if not student_code or not student_name:
            warnings.append("Student ID and Student Name are required to register/import into SQLite.")
        if df.empty or df["Marks Obtained"].isna().all() or df["Max Marks"].isna().all():
            blocking.append("At least one subject with Marks Obtained and Max Marks is required.")

        normalized = _json_safe({
            "info": info,
            "subjects": df.astype(object).where(pd.notna(df), None).to_dict(orient="records") if not df.empty else [],
            "issues": issues,
            "exists_in_db": bool(student_code and student_code.upper() in existing_db_codes),
            "source_file": raw_record.get("_source_file"),
            "pages": raw_record.get("_pages"),
        })

        if blocking:
            return "failed", student_code, student_name, normalized, "; ".join(blocking[:3])
        if is_dup_in_batch:
            return "duplicate", student_code, student_name, normalized, "Duplicate student record in uploaded batch."
        if warnings or not student_code or not student_name:
            return "needs_review", student_code, student_name, normalized, "; ".join(warnings[:3])
        return "valid", student_code, student_name, normalized, None

    if module == "dropout_prediction":
        if raw_record.get("_file_error"):
            return "failed", student_code, student_name, mapped, str(raw_record["_file_error"])
        res = predict_student(mapped)
        normalized = _json_safe({
            "features": mapped,
            "student_id": student_code,
            "student_name": student_name,
            "department": _clean_cell_val(mapped.get("department") or mapped.get("course")),
            "semester": _clean_cell_val(mapped.get("semester")),
        })
        if not res.get("ok"):
            return "failed", student_code, student_name, normalized, res.get("error") or "Missing or invalid dropout model features."
        if is_dup_in_batch:
            return "duplicate", student_code, student_name, normalized, "Duplicate student ID in uploaded batch."
        warn_msg = "; ".join(res.get("warnings", [])[:2]) if res.get("warnings") else None
        return "valid", student_code, student_name, normalized, warn_msg

    # academic_prediction
    if raw_record.get("_file_error"):
        return "failed", student_code, student_name, mapped, str(raw_record["_file_error"])

    normalized = _json_safe({
        "inputs": mapped,
        "subjects": raw_record.get("subjects"),
        "student_id": student_code,
        "student_name": student_name,
        "department": _clean_cell_val(mapped.get("department") or mapped.get("course")),
        "semester": _clean_cell_val(mapped.get("semester")),
    })
    if academic_mode == "uci_model":
        res = predict_academic_performance(academic_subject, academic_feature_set, mapped)
        if not res.get("ok"):
            return "failed", student_code, student_name, normalized, res.get("error") or "Invalid academic model inputs."
        if is_dup_in_batch:
            return "duplicate", student_code, student_name, normalized, "Duplicate student record in batch."
        return "valid", student_code, student_name, normalized, None

    if academic_mode == "marksheet_analysis":
        eval_payload = dict(mapped)
        if raw_record.get("subjects"):
            eval_payload["subjects"] = raw_record["subjects"]
        res = analyze_academic_marksheet_record(eval_payload)
        if not res.get("ok"):
            return "failed", student_code, student_name, normalized, res.get("error") or "Invalid marksheet record."
        if is_dup_in_batch:
            return "duplicate", student_code, student_name, normalized, "Duplicate student record in batch."
        return "valid", student_code, student_name, normalized, None

    return "failed", student_code, student_name, normalized, "Uploaded columns do not match UCI model features or marksheet fields."


# ---------------------------------------------------------------------------
# Staging uploaded files (multi-PDF, multi-file, Excel, CSV)
# ---------------------------------------------------------------------------
def _parse_uploaded_files_to_records(
    module: str,
    files: list[tuple[str, bytes]],
    use_ocr: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_records: list[dict[str, Any]] = []
    source_columns: list[str] = []
    seen_cols: set[str] = set()
    total_pages = 0
    failed_files: list[dict[str, str]] = []
    file_formats: set[str] = set()
    warnings: list[str] = []

    def _register_cols(cols: list[str]) -> None:
        for c in cols:
            if c not in seen_cols and not str(c).startswith("_"):
                seen_cols.add(c)
                source_columns.append(c)

    for orig_name, content in files:
        ok, ext, err = validate_uploaded_file_bytes(orig_name, content)
        safe = _safe_filename(orig_name)
        file_formats.add(ext.lstrip(".") or "unknown")
        if not ok:
            failed_files.append({"filename": safe, "error": err})
            raw_records.append({"_source_file": safe, "_file_error": err})
            continue

        if ext == ".pdf":
            pdf_res = extract_multi_student_pdf(
                content,
                filename=safe,
                use_ocr=use_ocr,
                max_file_mb=BULK_MAX_FILE_MB,
                max_pages=BULK_MAX_PDF_PAGES,
            )
            total_pages += int(pdf_res.get("pages") or 0)
            warnings.extend(pdf_res.get("warnings") or [])
            if not pdf_res.get("ok"):
                err_msg = "; ".join(pdf_res.get("errors") or ["PDF extraction failed."])
                failed_files.append({"filename": safe, "error": err_msg})
                raw_records.append({"_source_file": safe, "_file_error": err_msg})
                continue

            for stu in pdf_res.get("students") or []:
                info = stu.get("info") or {}
                subj_df = stu.get("subjects")
                subj_list = (
                    _json_safe(subj_df.astype(object).where(pd.notna(subj_df), None).to_dict(orient="records"))
                    if subj_df is not None and not subj_df.empty
                    else []
                )
                kv = stu.get("key_values") or {}
                rec: dict[str, Any] = {
                    "_source_file": safe,
                    "_pages": stu.get("pages", []),
                    "info": info,
                    "subjects": subj_list,
                    **{k: v for k, v in info.items() if v is not None},
                    **kv,
                }
                if subj_list:
                    rec["subjects"] = subj_list
                    _register_cols(["student_id", "student_name", "course", "semester", "subject", "marks_obtained", "max_marks"])
                _register_cols(list(info.keys()) + list(kv.keys()))
                raw_records.append(rec)
        else:
            try:
                df, truncated = _read_tabular_bytes(content, ext, max_rows=BULK_MAX_ROWS)
            except Exception as exc:
                err_msg = f"{safe}: failed reading spreadsheet ({type(exc).__name__}: {exc})."
                failed_files.append({"filename": safe, "error": err_msg})
                raw_records.append({"_source_file": safe, "_file_error": err_msg})
                continue

            if truncated:
                warnings.append(f"{safe}: exceeded {BULK_MAX_ROWS:,} row limit and was capped at {BULK_MAX_ROWS:,} rows.")
            if df.empty:
                err_msg = f"{safe}: spreadsheet contains no data rows."
                failed_files.append({"filename": safe, "error": err_msg})
                raw_records.append({"_source_file": safe, "_file_error": err_msg})
                continue

            cols = list(df.columns)
            _register_cols(cols)

            # For pdf_intelligence or long-format marksheets, group subject rows per student when possible.
            norm_map = auto_detect_column_mapping(cols, ["student_id", "student_name", "subject", "marks_obtained", "max_marks", "semester", "course", "code", "grade", "result", "attendance", "sgpa", "cgpa", "percentage", "backlogs"])
            has_subject_col = "subject" in norm_map and ("student_id" in norm_map or "student_name" in norm_map)

            if module in ("pdf_intelligence", "academic_prediction") and has_subject_col and "G1" not in cols and "studytime" not in cols:
                sid_col = norm_map.get("student_id")
                sname_col = norm_map.get("student_name")
                grouped: dict[str, dict[str, Any]] = {}
                ordered_keys: list[str] = []

                for row_dict in df.astype(object).where(pd.notna(df), None).to_dict(orient="records"):
                    if len(raw_records) + len(ordered_keys) >= BULK_MAX_ROWS:
                        warnings.append(f"Row cap ({BULK_MAX_ROWS:,} students) reached.")
                        break
                    sid_val = _clean_cell_val(row_dict.get(sid_col)) if sid_col else None
                    sname_val = _clean_cell_val(row_dict.get(sname_col)) if sname_col else None
                    key = str(sid_val).strip().upper() if sid_val else (f"NAME:{str(sname_val).strip().lower()}" if sname_val else f"ROW:{len(ordered_keys)}")
                    if key not in grouped:
                        info = {
                            "student_id": sid_val,
                            "student_name": sname_val,
                            "course": _clean_cell_val(row_dict.get(norm_map.get("course", ""))) if norm_map.get("course") else None,
                            "semester": _clean_cell_val(row_dict.get(norm_map.get("semester", ""))) if norm_map.get("semester") else None,
                            "attendance": _clean_cell_val(row_dict.get(norm_map.get("attendance", ""))) if norm_map.get("attendance") else None,
                            "sgpa": _clean_cell_val(row_dict.get(norm_map.get("sgpa", ""))) if norm_map.get("sgpa") else None,
                            "cgpa": _clean_cell_val(row_dict.get(norm_map.get("cgpa", ""))) if norm_map.get("cgpa") else None,
                            "percentage": _clean_cell_val(row_dict.get(norm_map.get("percentage", ""))) if norm_map.get("percentage") else None,
                            "backlogs": _clean_cell_val(row_dict.get(norm_map.get("backlogs", ""))) if norm_map.get("backlogs") else None,
                        }
                        grouped[key] = {
                            "_source_file": safe,
                            "info": info,
                            "subjects": [],
                            **{k: v for k, v in info.items() if v is not None},
                            **row_dict,
                        }
                        ordered_keys.append(key)

                    grouped[key]["subjects"].append({
                        "Semester": _clean_cell_val(row_dict.get(norm_map.get("semester", ""))) or grouped[key]["info"].get("semester") or 1,
                        "Code": _clean_cell_val(row_dict.get(norm_map.get("code", ""))) if norm_map.get("code") else None,
                        "Subject": _clean_cell_val(row_dict.get(norm_map.get("subject", ""))),
                        "Marks Obtained": _clean_cell_val(row_dict.get(norm_map.get("marks_obtained", ""))) if norm_map.get("marks_obtained") else None,
                        "Max Marks": _clean_cell_val(row_dict.get(norm_map.get("max_marks", ""))) if norm_map.get("max_marks") else None,
                        "Grade": _clean_cell_val(row_dict.get(norm_map.get("grade", ""))) if norm_map.get("grade") else None,
                        "Result": _clean_cell_val(row_dict.get(norm_map.get("result", ""))) if norm_map.get("result") else None,
                        "Check": "",
                    })

                for key in ordered_keys:
                    raw_records.append(grouped[key])
            else:
                for row_dict in df.astype(object).where(pd.notna(df), None).to_dict(orient="records"):
                    if len(raw_records) >= BULK_MAX_ROWS:
                        warnings.append(f"Row cap ({BULK_MAX_ROWS:,} students) reached.")
                        break
                    raw_records.append({"_source_file": safe, **row_dict})

    return raw_records, {
        "source_columns": source_columns,
        "total_files": len(files),
        "total_pages": total_pages,
        "failed_files": failed_files,
        "file_formats": sorted(file_formats),
        "warnings": list(dict.fromkeys(warnings)),
    }


def _compute_compatibility(
    module: str,
    source_columns: list[str],
    mapping: dict[str, str],
    academic_subject: str,
    academic_feature_set: str,
) -> dict[str, Any]:
    effective_cols = set(source_columns) | {target for target, src in mapping.items() if src}
    if module == "dropout_prediction":
        return validate_dropout_schema_compatibility(effective_cols)
    if module == "academic_prediction":
        return validate_academic_schema_compatibility(effective_cols, academic_subject, academic_feature_set)
    # pdf_intelligence
    has_marks = bool({"subject", "marks_obtained", "max_marks"} & {_normalize_col(c) for c in effective_cols} or {"subjects", "subject"} & effective_cols)
    return {
        "compatible": True,
        "mode": "marksheet_import",
        "model_version": "marksheet-extractor-1.0",
        "message": (
            "Marksheet fields detected and ready for review/import."
            if has_marks
            else "Review or map columns below (Subject, Marks Obtained, Max Marks) before importing."
        ),
        "missing_features": [],
    }


def _recalculate_staged_counts(connection, batch_id: int) -> dict[str, Any]:
    rows = connection.execute(
        "SELECT status, error_message, normalized_data_json FROM batch_items WHERE batch_id = ?",
        (batch_id,),
    ).fetchall()
    counts = {
        "total_records": len(rows),
        "valid_records": 0,
        "needs_review_records": 0,
        "duplicate_records": 0,
        "failed_records": 0,
        "succeeded_records": 0,
        "skipped_records": 0,
        "missing_fields_count": 0,
    }
    for r in rows:
        st = r["status"]
        if st == "valid":
            counts["valid_records"] += 1
        elif st == "needs_review":
            counts["needs_review_records"] += 1
        elif st == "duplicate":
            counts["duplicate_records"] += 1
        elif st == "failed":
            counts["failed_records"] += 1
        elif st in ("succeeded", "imported"):
            counts["succeeded_records"] += 1
        elif st == "skipped":
            counts["skipped_records"] += 1
        if r["error_message"] and ("missing" in r["error_message"].lower() or "required" in r["error_message"].lower()):
            counts["missing_fields_count"] += 1
    return counts


def stage_bulk_upload(
    module: str,
    files: list[tuple[str, bytes]],
    use_ocr: bool = False,
    academic_subject: str = "math",
    academic_feature_set: str = "early",
) -> dict[str, Any]:
    if module not in VALID_MODULES:
        raise ValueError(f"Unsupported bulk module '{module}'.")
    if not files:
        raise ValueError("Please upload at least one .pdf, .xlsx, .xls, or .csv file.")
    if len(files) > BULK_MAX_FILES_PER_UPLOAD:
        raise ValueError(f"Maximum {BULK_MAX_FILES_PER_UPLOAD} files per batch upload.")

    ensure_data_directory()
    batch_uid = uuid.uuid4().hex[:16]
    temp_dir = _batch_temp_dir(batch_uid)
    temp_dir.mkdir(parents=True, exist_ok=True)

    # Persist sanitized temp uploads briefly inside isolated UUID folder (cleaned on completion/delete)
    hasher = hashlib.sha256()
    display_names: list[str] = []
    for idx, (orig_name, content) in enumerate(files):
        safe = _safe_filename(orig_name)
        display_names.append(safe)
        hasher.update(safe.encode("utf-8", errors="ignore"))
        hasher.update(content[:65536])
        (temp_dir / f"{idx:03d}_{safe}").write_bytes(content)

    raw_records, meta = _parse_uploaded_files_to_records(module, files, use_ocr=use_ocr)
    target_spec = _target_fields_for_module(module, academic_subject, academic_feature_set)
    mapping = auto_detect_column_mapping(meta["source_columns"], target_spec["all_target_fields"])
    compat = _compute_compatibility(
        module,
        meta["source_columns"],
        mapping,
        academic_subject,
        academic_feature_set,
    )
    academic_mode = str(compat.get("mode") or "incompatible")

    with get_connection() as connection:
        existing_db_codes = {
            str(r["student_id"]).strip().upper()
            for r in connection.execute("SELECT student_id FROM students").fetchall()
            if r["student_id"]
        }

        seen_keys: set[str] = set()
        staged_rows: list[tuple] = []
        valid_count = 0
        failed_count = 0
        review_count = 0
        dup_count = 0

        for idx, raw in enumerate(raw_records, start=1):
            st, s_code, s_name, norm, err_msg = _validate_single_staged_item(
                module=module,
                raw_record=raw,
                mapping=mapping,
                academic_subject=academic_subject,
                academic_feature_set=academic_feature_set,
                academic_mode=academic_mode,
                seen_keys=seen_keys,
                existing_db_codes=existing_db_codes,
            )
            if st == "valid":
                valid_count += 1
            elif st == "failed":
                failed_count += 1
            elif st == "needs_review":
                review_count += 1
            elif st == "duplicate":
                dup_count += 1

            rec_key = (s_code or "").upper() or f"ROW_{idx}"
            staged_rows.append((
                idx,
                rec_key,
                s_code,
                s_name,
                json.dumps(_json_safe(raw)),
                json.dumps(_json_safe(norm)),
                st,
                err_msg,
            ))

        orig_label = display_names[0] if len(display_names) == 1 else f"{len(display_names)} files ({display_names[0]}, ...)"
        config_payload = {
            "source_columns": meta["source_columns"],
            "column_mapping": mapping,
            "target_fields": target_spec,
            "use_ocr": use_ocr,
            "academic_subject": academic_subject,
            "academic_feature_set": academic_feature_set,
            "academic_mode": academic_mode,
            "compatibility": compat,
            "total_files": meta["total_files"],
            "total_pages": meta["total_pages"],
            "failed_files": meta["failed_files"],
            "warnings": meta["warnings"],
        }
        summary_payload = {
            "total_files": meta["total_files"],
            "total_pages": meta["total_pages"],
            "total_records": len(staged_rows),
            "valid_records": valid_count,
            "needs_review_records": review_count,
            "duplicate_records": dup_count,
            "failed_records": failed_count,
            "failed_files": meta["failed_files"],
        }

        cur = connection.execute(
            """
            INSERT INTO batch_jobs
                (batch_uid, module, original_filename, file_format, model_version, file_hash,
                 total_records, valid_records, failed_records, status, config_json, summary_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'staged', ?, ?)
            """,
            (
                batch_uid,
                module,
                orig_label,
                ",".join(meta["file_formats"]),
                compat.get("model_version") or target_spec.get("model_version"),
                hasher.hexdigest()[:24],
                len(staged_rows),
                valid_count + review_count,
                failed_count,
                json.dumps(_json_safe(config_payload)),
                json.dumps(_json_safe(summary_payload)),
            ),
        )
        batch_id = int(cur.lastrowid)

        connection.executemany(
            """
            INSERT INTO batch_items
                (batch_id, row_index, record_key, student_code, student_name,
                 raw_data_json, normalized_data_json, status, error_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [(batch_id, *row_vals) for row_vals in staged_rows],
        )

    logger.info("Staged batch %s module=%s records=%d", batch_uid, module, len(staged_rows))
    return get_batch_details(batch_id, preview_limit=MAX_PREVIEW_ROWS)


def update_batch_mapping(
    batch_id: int,
    column_mapping: dict[str, str],
    academic_subject: str | None = None,
    academic_feature_set: str | None = None,
) -> dict[str, Any]:
    with get_connection() as connection:
        job = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if job is None:
            raise ValueError("Batch not found.")
        if job["status"] == "processing":
            raise ValueError("Cannot update column mapping while batch is processing.")

        cfg = json.loads(job["config_json"] or "{}")
        subj = academic_subject or cfg.get("academic_subject", "math")
        fset = academic_feature_set or cfg.get("academic_feature_set", "early")
        module = job["module"]

        compat = _compute_compatibility(
            module,
            cfg.get("source_columns", []),
            column_mapping,
            subj,
            fset,
        )
        academic_mode = str(compat.get("mode") or "incompatible")
        target_spec = _target_fields_for_module(module, subj, fset)

        cfg.update({
            "column_mapping": column_mapping,
            "academic_subject": subj,
            "academic_feature_set": fset,
            "academic_mode": academic_mode,
            "compatibility": compat,
            "target_fields": target_spec,
        })

        existing_db_codes = {
            str(r["student_id"]).strip().upper()
            for r in connection.execute("SELECT student_id FROM students").fetchall()
            if r["student_id"]
        }
        items = connection.execute(
            "SELECT id, row_index, raw_data_json FROM batch_items WHERE batch_id = ? ORDER BY row_index ASC",
            (batch_id,),
        ).fetchall()

        seen_keys: set[str] = set()
        valid_total = 0
        failed_total = 0
        for item in items:
            raw = json.loads(item["raw_data_json"])
            st, s_code, s_name, norm, err_msg = _validate_single_staged_item(
                module=module,
                raw_record=raw,
                mapping=column_mapping,
                academic_subject=subj,
                academic_feature_set=fset,
                academic_mode=academic_mode,
                seen_keys=seen_keys,
                existing_db_codes=existing_db_codes,
            )
            if st in ("valid", "needs_review"):
                valid_total += 1
            elif st == "failed":
                failed_total += 1
            connection.execute(
                """
                UPDATE batch_items
                SET student_code = ?, student_name = ?, normalized_data_json = ?, status = ?, error_message = ?
                WHERE id = ?
                """,
                (s_code, s_name, json.dumps(_json_safe(norm)), st, err_msg, item["id"]),
            )

        counts = _recalculate_staged_counts(connection, batch_id)
        summary = json.loads(job["summary_json"] or "{}")
        summary.update(counts)
        connection.execute(
            """
            UPDATE batch_jobs
            SET model_version = ?, valid_records = ?, failed_records = ?, config_json = ?, summary_json = ?
            WHERE id = ?
            """,
            (
                compat.get("model_version") or job["model_version"],
                valid_total,
                failed_total,
                json.dumps(_json_safe(cfg)),
                json.dumps(_json_safe(summary)),
                batch_id,
            ),
        )

    return get_batch_details(batch_id, preview_limit=MAX_PREVIEW_ROWS)


def update_staged_item(
    batch_id: int,
    item_id: int,
    updates: dict[str, Any],
) -> dict[str, Any]:
    with get_connection() as connection:
        job = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if job is None:
            raise ValueError("Batch not found.")
        item = connection.execute(
            "SELECT * FROM batch_items WHERE id = ? AND batch_id = ?",
            (item_id, batch_id),
        ).fetchone()
        if item is None:
            raise ValueError("Batch item not found.")

        cfg = json.loads(job["config_json"] or "{}")
        raw = json.loads(item["raw_data_json"])
        if "info" in updates and isinstance(updates["info"], dict):
            raw["info"] = {**(raw.get("info") or {}), **updates["info"]}
            raw.update({k: v for k, v in updates["info"].items() if v is not None})
        if "subjects" in updates and isinstance(updates["subjects"], list):
            raw["subjects"] = updates["subjects"]
        if "fields" in updates and isinstance(updates["fields"], dict):
            raw.update(updates["fields"])

        raw.pop("_file_error", None)

        existing_db_codes = {
            str(r["student_id"]).strip().upper()
            for r in connection.execute("SELECT student_id FROM students").fetchall()
            if r["student_id"]
        }
        st, s_code, s_name, norm, err_msg = _validate_single_staged_item(
            module=job["module"],
            raw_record=raw,
            mapping=cfg.get("column_mapping") or {},
            academic_subject=cfg.get("academic_subject", "math"),
            academic_feature_set=cfg.get("academic_feature_set", "early"),
            academic_mode=cfg.get("academic_mode", "incompatible"),
            seen_keys=set(),
            existing_db_codes=existing_db_codes,
        )
        connection.execute(
            """
            UPDATE batch_items
            SET student_code = ?, student_name = ?, raw_data_json = ?, normalized_data_json = ?, status = ?, error_message = ?
            WHERE id = ?
            """,
            (s_code, s_name, json.dumps(_json_safe(raw)), json.dumps(_json_safe(norm)), st, err_msg, item_id),
        )
        counts = _recalculate_staged_counts(connection, batch_id)
        summary = json.loads(job["summary_json"] or "{}")
        summary.update(counts)
        connection.execute(
            "UPDATE batch_jobs SET valid_records = ?, failed_records = ?, summary_json = ? WHERE id = ?",
            (counts["valid_records"] + counts["needs_review_records"], counts["failed_records"], json.dumps(_json_safe(summary)), batch_id),
        )
    return get_batch_item(batch_id, item_id)


def delete_staged_item(batch_id: int, item_id: int) -> dict[str, Any]:
    with get_connection() as connection:
        job = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if job is None:
            raise ValueError("Batch not found.")
        cur = connection.execute("DELETE FROM batch_items WHERE id = ? AND batch_id = ?", (item_id, batch_id))
        if cur.rowcount == 0:
            raise ValueError("Batch item not found.")
        counts = _recalculate_staged_counts(connection, batch_id)
        summary = json.loads(job["summary_json"] or "{}")
        summary.update(counts)
        connection.execute(
            "UPDATE batch_jobs SET total_records = ?, valid_records = ?, failed_records = ?, summary_json = ? WHERE id = ?",
            (
                counts["total_records"],
                counts["valid_records"] + counts["needs_review_records"],
                counts["failed_records"],
                json.dumps(_json_safe(summary)),
                batch_id,
            ),
        )
    return {"deleted": True, "item_id": item_id, **counts}


# ---------------------------------------------------------------------------
# Background chunked execution & retry (error-isolated per student)
# ---------------------------------------------------------------------------
def _resolve_or_create_student(connection, code: str | None, name: str | None, department: str | None, semester: Any, create_missing: bool) -> int | None:
    if not code:
        return None
    row = connection.execute("SELECT id FROM students WHERE student_id = ?", (code,)).fetchone()
    if row is not None:
        return int(row["id"])
    if not create_missing:
        return None
    clean_name = name or f"Student {code}"
    sem_int = None
    if semester is not None and str(semester).strip() != "":
        try:
            sem_int = int(float(semester))
        except (TypeError, ValueError):
            sem_int = None
    cur = connection.execute(
        "INSERT INTO students (student_id, student_name, department, semester) VALUES (?, ?, ?, ?)",
        (code, clean_name, department, sem_int),
    )
    return int(cur.lastrowid)


def _execute_batch_worker(batch_id: int, options: dict[str, Any], retry_failed_only: bool = False) -> None:
    try:
        with get_connection() as connection:
            job = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
            if job is None:
                return
            module = job["module"]
            cfg = json.loads(job["config_json"] or "{}")
            batch_uid = job["batch_uid"]

            selected_ids = options.get("selected_item_ids")
            if retry_failed_only:
                # Include items that remain 'failed' as well as edited items promoted back to 'valid'/'needs_review'
                item_rows = connection.execute(
                    "SELECT * FROM batch_items WHERE batch_id = ? AND status IN ('failed', 'valid', 'needs_review') ORDER BY row_index ASC",
                    (batch_id,),
                ).fetchall()
            elif selected_ids:
                placeholders = ",".join("?" for _ in selected_ids)
                item_rows = connection.execute(
                    f"SELECT * FROM batch_items WHERE batch_id = ? AND id IN ({placeholders}) ORDER BY row_index ASC",
                    [batch_id, *selected_ids],
                ).fetchall()
            else:
                # Never re-process already succeeded/imported records
                item_rows = connection.execute(
                    "SELECT * FROM batch_items WHERE batch_id = ? AND status NOT IN ('succeeded', 'imported') ORDER BY row_index ASC",
                    (batch_id,),
                ).fetchall()

        total_target = len(item_rows)
        save_predictions = bool(options.get("save_predictions", True))
        create_students = bool(options.get("create_missing_students", True))
        skip_duplicates = bool(options.get("skip_duplicates", True))
        academic_subject = cfg.get("academic_subject", "math")
        academic_feature_set = cfg.get("academic_feature_set", "early")
        academic_mode = cfg.get("academic_mode", "incompatible")

        processed = 0
        cancelled = False

        for start in range(0, total_target, BULK_CHUNK_SIZE):
            chunk = item_rows[start : start + BULK_CHUNK_SIZE]
            with get_connection() as connection:
                flag_row = connection.execute(
                    "SELECT cancel_requested FROM batch_jobs WHERE id = ?",
                    (batch_id,),
                ).fetchone()
                if flag_row and flag_row["cancel_requested"]:
                    cancelled = True
                    break

                for item in chunk:
                    item_id = int(item["id"])
                    cur_status = item["status"]
                    if skip_duplicates and cur_status == "duplicate":
                        connection.execute(
                            "UPDATE batch_items SET status = 'skipped', error_message = ? WHERE id = ?",
                            ("Skipped duplicate student record.", item_id),
                        )
                        processed += 1
                        continue

                    if cur_status == "failed" and not retry_failed_only:
                        processed += 1
                        continue

                    norm = json.loads(item["normalized_data_json"] or "{}")
                    try:
                        if module == "pdf_intelligence":
                            info = norm.get("info") or {}
                            subjects = norm.get("subjects") or []
                            df = clean_subjects_df(pd.DataFrame(subjects, columns=SUBJECT_COLUMNS) if subjects else None)
                            valid_rows = []
                            for _, s_row in df.iterrows():
                                subj_name = str(s_row["Subject"] or "").strip()
                                marks_v = s_row["Marks Obtained"]
                                max_v = s_row["Max Marks"]
                                if not subj_name or pd.isna(marks_v) or pd.isna(max_v):
                                    continue
                                sem_v = s_row["Semester"] if not pd.isna(s_row["Semester"]) else (info.get("semester") or 1)
                                valid_rows.append({
                                    "semester": int(float(sem_v)),
                                    "subject": subj_name,
                                    "marks": float(marks_v),
                                    "max_marks": float(max_v),
                                })
                            if not valid_rows:
                                raise ValueError("No valid subject rows with Marks Obtained and Max Marks.")
                            att_val = info.get("attendance")
                            attendance = float(att_val) if att_val is not None and not pd.isna(att_val) else None
                            outcome = import_student_marksheet_with_connection(
                                connection=connection,
                                document_id=None,
                                target_student_db_id=None,
                                create_new_student=True,
                                info=info,
                                valid_rows=valid_rows,
                                attendance=attendance,
                            )
                            if not outcome.get("ok"):
                                raise ValueError(outcome.get("error") or "Import validation failed.")
                            res_json = {
                                "imported_count": outcome["inserted"],
                                "student": outcome["student"],
                                "sgpa": info.get("sgpa"),
                                "percentage": info.get("percentage"),
                            }
                            connection.execute(
                                "UPDATE batch_items SET status = 'imported', result_json = ?, error_message = NULL WHERE id = ?",
                                (json.dumps(_json_safe(res_json)), item_id),
                            )

                        elif module == "dropout_prediction":
                            features = norm.get("features") or {}
                            pred = predict_student(features)
                            if not pred.get("ok"):
                                raise ValueError(pred.get("error") or "Invalid 20-feature inputs.")

                            pred_id = item["prediction_id"]
                            if save_predictions and pred_id is None:
                                # Guard against duplicate prediction insertion on batch retry
                                existing_pred = connection.execute(
                                    "SELECT id FROM predictions WHERE batch_item_id = ?",
                                    (item_id,),
                                ).fetchone()
                                if existing_pred is not None:
                                    pred_id = int(existing_pred["id"])
                                else:
                                    db_stu_id = _resolve_or_create_student(
                                        connection,
                                        item["student_code"],
                                        item["student_name"],
                                        norm.get("department"),
                                        norm.get("semester"),
                                        create_students,
                                    )
                                    if db_stu_id is not None:
                                        details = json.dumps({
                                            "flagged": pred.get("flagged"),
                                            "alert_threshold": pred.get("alert_threshold"),
                                            "drivers_up": pred.get("drivers_up", []),
                                            "drivers_down": pred.get("drivers_down", []),
                                            "explanation": pred.get("explanation", []),
                                            "batch_id": batch_id,
                                        })
                                        p_cur = connection.execute(
                                            """
                                            INSERT INTO predictions
                                                (student_id, risk_score, risk_level, model_version, prediction_type, details_json, batch_item_id)
                                            VALUES (?, ?, ?, ?, 'dropout', ?, ?)
                                            """,
                                            (
                                                db_stu_id,
                                                pred["dropout_probability"],
                                                pred["risk_level"],
                                                MODEL_VERSION,
                                                details,
                                                item_id,
                                            ),
                                        )
                                        pred_id = int(p_cur.lastrowid)

                            pred_out = {**pred, "saved_prediction_id": pred_id, "timestamp": _utc_now_iso()}
                            connection.execute(
                                "UPDATE batch_items SET status = 'succeeded', result_json = ?, prediction_id = ?, error_message = NULL WHERE id = ?",
                                (json.dumps(_json_safe(pred_out)), pred_id, item_id),
                            )

                        else:  # academic_prediction
                            inputs = norm.get("inputs") or {}
                            if academic_mode == "uci_model":
                                res = predict_academic_performance(academic_subject, academic_feature_set, inputs)
                                model_ver = f"uci-{academic_subject}-{academic_feature_set}"
                                score_norm = round(float(res.get("predicted_g3", 0)) / 20.0, 4) if res.get("ok") else None
                            elif academic_mode == "marksheet_analysis":
                                eval_in = dict(inputs)
                                if norm.get("subjects"):
                                    eval_in["subjects"] = norm["subjects"]
                                res = analyze_academic_marksheet_record(eval_in)
                                model_ver = "marksheet-cohort-evaluator-1.0"
                                score_norm = round(float(res.get("current_percentage", 0)) / 100.0, 4) if res.get("ok") else None
                            else:
                                raise ValueError("Incompatible academic inputs; map required columns first.")

                            if not res.get("ok"):
                                raise ValueError(res.get("error") or "Academic analysis failed.")

                            pred_id = item["prediction_id"]
                            if save_predictions and pred_id is None and item["student_code"]:
                                existing_pred = connection.execute(
                                    "SELECT id FROM predictions WHERE batch_item_id = ?",
                                    (item_id,),
                                ).fetchone()
                                if existing_pred is not None:
                                    pred_id = int(existing_pred["id"])
                                else:
                                    db_stu_id = _resolve_or_create_student(
                                        connection,
                                        item["student_code"],
                                        item["student_name"],
                                        norm.get("department"),
                                        norm.get("semester"),
                                        create_students,
                                    )
                                    if db_stu_id is not None:
                                        p_cur = connection.execute(
                                            """
                                            INSERT INTO predictions
                                                (student_id, risk_score, risk_level, model_version, prediction_type, details_json, batch_item_id)
                                            VALUES (?, ?, ?, ?, 'academic', ?, ?)
                                            """,
                                            (
                                                db_stu_id,
                                                score_norm,
                                                res.get("status", "On Track"),
                                                model_ver,
                                                json.dumps(_json_safe(res)),
                                                item_id,
                                            ),
                                        )
                                        pred_id = int(p_cur.lastrowid)

                            res_out = {**res, "saved_prediction_id": pred_id, "timestamp": _utc_now_iso()}
                            connection.execute(
                                "UPDATE batch_items SET status = 'succeeded', result_json = ?, prediction_id = ?, error_message = NULL WHERE id = ?",
                                (json.dumps(_json_safe(res_out)), pred_id, item_id),
                            )

                    except Exception as exc:
                        connection.execute(
                            "UPDATE batch_items SET status = 'failed', error_message = ? WHERE id = ?",
                            (str(exc)[:400], item_id),
                        )

                    processed += 1

                # Persist chunk progress
                pct = round((processed / total_target) * 100.0, 1) if total_target else 100.0
                counts = _recalculate_staged_counts(connection, batch_id)
                connection.execute(
                    """
                    UPDATE batch_jobs
                    SET processed_records = ?, succeeded_records = ?, failed_records = ?,
                        skipped_records = ?, progress_pct = ?
                    WHERE id = ?
                    """,
                    (
                        processed,
                        counts["succeeded_records"],
                        counts["failed_records"],
                        counts["skipped_records"],
                        pct,
                        batch_id,
                    ),
                )

        # Finalize batch summary metrics
        with get_connection() as connection:
            all_items = connection.execute(
                "SELECT status, result_json, error_message FROM batch_items WHERE batch_id = ?",
                (batch_id,),
            ).fetchall()
            counts = _recalculate_staged_counts(connection, batch_id)
            high_risk = med_risk = low_risk = 0
            probs: list[float] = []
            perf_categories: dict[str, int] = {}
            errors_list: list[str] = []
            for row in all_items:
                if row["error_message"] and row["status"] == "failed" and len(errors_list) < 10:
                    errors_list.append(row["error_message"])
                if row["result_json"]:
                    rj = json.loads(row["result_json"])
                    rl = rj.get("risk_level")
                    if rl == "High":
                        high_risk += 1
                    elif rl == "Medium":
                        med_risk += 1
                    elif rl == "Low":
                        low_risk += 1
                    if rj.get("dropout_probability") is not None:
                        probs.append(float(rj["dropout_probability"]))
                    cat = rj.get("performance_category")
                    if cat:
                        perf_categories[cat] = perf_categories.get(cat, 0) + 1

            avg_prob = round(sum(probs) / len(probs), 4) if probs else None
            if cancelled:
                final_status = "cancelled"
            elif counts["failed_records"] > 0 and counts["succeeded_records"] > 0:
                final_status = "completed_with_errors"
            elif counts["failed_records"] > 0 and counts["succeeded_records"] == 0:
                final_status = "failed"
            else:
                final_status = "completed"

            job = connection.execute("SELECT summary_json FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
            summary = json.loads((job["summary_json"] if job else None) or "{}")
            summary.update({
                **counts,
                "high_risk_students": high_risk,
                "medium_risk_students": med_risk,
                "low_risk_students": low_risk,
                "average_dropout_probability": avg_prob,
                "performance_categories": perf_categories,
            })

            connection.execute(
                """
                UPDATE batch_jobs
                SET processed_records = ?, succeeded_records = ?, failed_records = ?,
                    skipped_records = ?, progress_pct = ?, status = ?,
                    summary_json = ?, error_summary = ?, completed_at = ?
                WHERE id = ?
                """,
                (
                    counts["total_records"] if not cancelled else processed,
                    counts["succeeded_records"],
                    counts["failed_records"],
                    counts["skipped_records"],
                    100.0 if not cancelled else round((processed / total_target) * 100.0, 1) if total_target else 0.0,
                    final_status,
                    json.dumps(_json_safe(summary)),
                    "; ".join(errors_list[:5]) if errors_list else None,
                    _utc_now_iso(),
                    batch_id,
                ),
            )

        create_notification(
            title=f"Bulk {module.replace('_', ' ')} batch {final_status}",
            message=(
                f"Batch #{batch_id}: {counts['succeeded_records']} succeeded, "
                f"{counts['failed_records']} failed out of {counts['total_records']} record(s)."
            ),
            category="import" if module == "pdf_intelligence" else "prediction",
            severity="warning" if counts["failed_records"] > 0 else "info",
            source_key=f"batch_{batch_id}_{final_status}_{counts['succeeded_records']}",
            setting_key="notify_imports" if module == "pdf_intelligence" else "notify_high_risk",
        )
        cleanup_batch_temp_files(batch_uid)
        logger.info("Finished batch %s status=%s succeeded=%d failed=%d", batch_uid, final_status, counts["succeeded_records"], counts["failed_records"])
    except Exception as exc:
        logger.error("Batch worker %d crashed: %s", batch_id, type(exc).__name__)
        with get_connection() as connection:
            connection.execute(
                "UPDATE batch_jobs SET status = 'failed', error_summary = ?, completed_at = ? WHERE id = ?",
                (f"Worker failure: {type(exc).__name__}", _utc_now_iso(), batch_id),
            )


def start_batch_job(
    batch_id: int,
    options: dict[str, Any] | None = None,
    retry_failed_only: bool = False,
) -> dict[str, Any]:
    opts = options or {}
    with _JOB_LOCK:
        with get_connection() as connection:
            job = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
            if job is None:
                raise ValueError("Batch not found.")
            if job["status"] == "processing":
                raise ValueError("Batch is already running.")
            cfg = json.loads(job["config_json"] or "{}")
            compat = cfg.get("compatibility") or {}
            if not compat.get("compatible", True) and not retry_failed_only:
                raise ValueError(compat.get("message") or "Mapped columns are incompatible with the selected model.")

            connection.execute(
                "UPDATE batch_jobs SET status = 'processing', cancel_requested = 0, completed_at = NULL WHERE id = ?",
                (batch_id,),
            )

        run_sync = bool(opts.get("synchronous", False))
        if run_sync:
            _execute_batch_worker(batch_id, opts, retry_failed_only=retry_failed_only)
        else:
            _EXECUTOR.submit(_execute_batch_worker, batch_id, opts, retry_failed_only)

    return get_batch_details(batch_id, preview_limit=MAX_PREVIEW_ROWS)


def cancel_batch_job(batch_id: int) -> dict[str, Any]:
    with get_connection() as connection:
        job = connection.execute("SELECT id, status FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if job is None:
            raise ValueError("Batch not found.")
        connection.execute("UPDATE batch_jobs SET cancel_requested = 1 WHERE id = ?", (batch_id,))
    return get_batch_status(batch_id)


# ---------------------------------------------------------------------------
# Querying status, history, paginated items & exports
# ---------------------------------------------------------------------------
def _format_job_row(row) -> dict[str, Any]:
    d = dict(row)
    cfg = json.loads(d.pop("config_json", None) or "{}")
    summary = json.loads(d.pop("summary_json", None) or "{}")
    total = int(d.get("total_records") or 0)
    processed = int(d.get("processed_records") or 0)
    pct = float(d.get("progress_pct") or 0.0)
    d["progress_message"] = (
        f"Processing {processed:,} of {total:,} students — {pct:.1f}% completed"
        if d.get("status") == "processing"
        else f"{d.get('status', '').replace('_', ' ').title()} ({d.get('succeeded_records', 0):,} / {total:,})"
    )
    d["config"] = cfg
    d["summary"] = summary
    return _json_safe(d)


def get_batch_status(batch_id: int) -> dict[str, Any]:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if row is None:
            raise ValueError("Batch not found.")
    return _format_job_row(row)


def get_batch_details(batch_id: int, preview_limit: int = MAX_PREVIEW_ROWS) -> dict[str, Any]:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if row is None:
            raise ValueError("Batch not found.")
        items_rows = connection.execute(
            "SELECT * FROM batch_items WHERE batch_id = ? ORDER BY row_index ASC LIMIT ?",
            (batch_id, preview_limit),
        ).fetchall()
    out = _format_job_row(row)
    out["preview_items"] = [_format_item_row(r) for r in items_rows]
    return out


def _format_item_row(row) -> dict[str, Any]:
    d = dict(row)
    d["raw_data"] = json.loads(d.pop("raw_data_json", None) or "{}")
    d["normalized_data"] = json.loads(d.pop("normalized_data_json", None) or "{}")
    d["result"] = json.loads(d.pop("result_json", None) or "null")
    return _json_safe(d)


def get_batch_item(batch_id: int, item_id: int) -> dict[str, Any]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM batch_items WHERE batch_id = ? AND id = ?",
            (batch_id, item_id),
        ).fetchone()
        if row is None:
            raise ValueError("Batch item not found.")
    return _format_item_row(row)


def list_batch_items(
    batch_id: int,
    status: str | None = None,
    risk_level: str | None = None,
    search: str | None = None,
    sort_by: str = "row_index",
    sort_dir: str = "asc",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    sort_col = {
        "row_index": "row_index",
        "student_code": "student_code",
        "student_name": "student_name",
        "status": "status",
    }.get(sort_by, "row_index")
    direction = "DESC" if sort_dir.lower() == "desc" else "ASC"

    clauses = ["batch_id = ?"]
    params: list[Any] = [batch_id]
    if status and status.strip() and status != "all":
        clauses.append("status = ?")
        params.append(status.strip())
    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append("(student_code LIKE ? OR student_name LIKE ? OR error_message LIKE ?)")
        params.extend([term, term, term])
    if risk_level and risk_level.strip() and risk_level != "all":
        clauses.append("result_json LIKE ?")
        params.append(f'%"{risk_level.strip()}"%')

    where_sql = "WHERE " + " AND ".join(clauses)
    with get_connection() as connection:
        total = connection.execute(f"SELECT COUNT(*) FROM batch_items {where_sql}", params).fetchone()[0]
        rows = connection.execute(
            f"""
            SELECT * FROM batch_items
            {where_sql}
            ORDER BY {sort_col} {direction}, row_index ASC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    return {
        "total": int(total),
        "limit": limit,
        "offset": offset,
        "items": [_format_item_row(r) for r in rows],
    }


def list_batch_history(module: str | None = None, limit: int = 50) -> dict[str, Any]:
    with get_connection() as connection:
        if module:
            rows = connection.execute(
                "SELECT * FROM batch_jobs WHERE module = ? ORDER BY id DESC LIMIT ?",
                (module, limit),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM batch_jobs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return {"items": [_format_job_row(r) for r in rows], "total": len(rows)}


def delete_batch_job(batch_id: int) -> dict[str, Any]:
    with get_connection() as connection:
        row = connection.execute("SELECT batch_uid FROM batch_jobs WHERE id = ?", (batch_id,)).fetchone()
        if row is None:
            raise ValueError("Batch not found.")
        batch_uid = row["batch_uid"]
        connection.execute("DELETE FROM batch_jobs WHERE id = ?", (batch_id,))
    cleanup_batch_temp_files(batch_uid)
    return {"deleted_id": batch_id, "message": "Batch deleted successfully."}


# ---------------------------------------------------------------------------
# Exports (CSV, Excel .xlsx, Branded A4 PDF)
# ---------------------------------------------------------------------------
def _flatten_export_rows(job: dict[str, Any], items: list[dict[str, Any]]) -> tuple[list[str], list[list[Any]]]:
    module = job["module"]
    if module == "dropout_prediction":
        headers = ["Row", "Student ID", "Student Name", "Dropout Probability (%)", "Risk Category", "Status", "Model Version", "Prediction Timestamp", "Error / Note"]
        rows = []
        for it in items:
            res = it.get("result") or {}
            prob = f"{float(res['dropout_probability']) * 100:.2f}%" if res.get("dropout_probability") is not None else ""
            rows.append([
                it["row_index"],
                it.get("student_code") or "",
                it.get("student_name") or "",
                prob,
                res.get("risk_level") or "",
                it["status"],
                res.get("model_version") or job.get("model_version") or "",
                res.get("timestamp") or job.get("completed_at") or "",
                it.get("error_message") or "",
            ])
        return headers, rows

    if module == "academic_prediction":
        headers = ["Row", "Student ID", "Student Name", "Subject / Mode", "Semester", "Total Marks", "Percentage / Grade", "Predicted G3", "Academic Category", "Status", "Recommendations", "Error / Note"]
        rows = []
        for it in items:
            res = it.get("result") or {}
            norm = it.get("normalized_data") or {}
            pct_or_grade = ""
            if res.get("current_percentage") is not None:
                pct_or_grade = f"{res['current_percentage']}% ({res.get('grade', '')})"
            elif res.get("grade"):
                pct_or_grade = str(res["grade"])
            total_m = ""
            if res.get("total_marks") is not None and res.get("total_max_marks") is not None:
                total_m = f"{res['total_marks']} / {res['total_max_marks']}"
            rows.append([
                it["row_index"],
                it.get("student_code") or "",
                it.get("student_name") or "",
                res.get("subject") or res.get("analysis_mode") or "",
                res.get("semester") or norm.get("semester") or "",
                total_m,
                pct_or_grade,
                res.get("predicted_g3") if res.get("predicted_g3") is not None else "",
                res.get("performance_category") or "",
                res.get("status") or it["status"],
                " | ".join(res.get("recommendations") or []),
                it.get("error_message") or "",
            ])
        return headers, rows

    # pdf_intelligence
    headers = ["Row", "Student ID", "Student Name", "Source File", "Semester", "Subjects Count", "SGPA", "Percentage", "Status", "Issues / Error"]
    rows = []
    for it in items:
        norm = it.get("normalized_data") or {}
        info = norm.get("info") or {}
        subjs = norm.get("subjects") or []
        rows.append([
            it["row_index"],
            it.get("student_code") or info.get("student_id") or "",
            it.get("student_name") or info.get("student_name") or "",
            norm.get("source_file") or "",
            info.get("semester") or "",
            len(subjs),
            info.get("sgpa") if info.get("sgpa") is not None else "",
            info.get("percentage") if info.get("percentage") is not None else "",
            it["status"],
            it.get("error_message") or "",
        ])
    return headers, rows


def export_batch_results(
    batch_id: int,
    fmt: str = "csv",
    scope: str = "all",
) -> tuple[bytes, str, str]:
    job = get_batch_status(batch_id)
    with get_connection() as connection:
        if scope == "failed":
            rows = connection.execute(
                "SELECT * FROM batch_items WHERE batch_id = ? AND status = 'failed' ORDER BY row_index ASC",
                (batch_id,),
            ).fetchall()
        elif scope == "succeeded":
            rows = connection.execute(
                "SELECT * FROM batch_items WHERE batch_id = ? AND status IN ('succeeded', 'imported') ORDER BY row_index ASC",
                (batch_id,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM batch_items WHERE batch_id = ? ORDER BY row_index ASC",
                (batch_id,),
            ).fetchall()

    items = [_format_item_row(r) for r in rows]
    headers, table_rows = _flatten_export_rows(job, items)
    stem = f"edupredict_{job['module']}_batch_{batch_id}_{scope}"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        for r in table_rows:
            writer.writerow([_csv_safe(v) for v in r])
        return buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", f"{stem}.csv"

    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Batch Results"
        header_fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        ws.append(headers)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
        for r in table_rows:
            ws.append([_csv_safe(v) if isinstance(v, str) else v for v in r])

        ws_sum = wb.create_sheet("Summary")
        summary = job.get("summary") or {}
        ws_sum.append(["Metric", "Value"])
        ws_sum.append(["Batch ID", job["id"]])
        ws_sum.append(["Module", job["module"]])
        ws_sum.append(["Filename", job["original_filename"]])
        ws_sum.append(["Model Version", job.get("model_version") or "N/A"])
        ws_sum.append(["Status", job["status"]])
        ws_sum.append(["Total Records", job["total_records"]])
        ws_sum.append(["Succeeded", job["succeeded_records"]])
        ws_sum.append(["Failed", job["failed_records"]])
        ws_sum.append(["High Risk Students", summary.get("high_risk_students", "")])
        ws_sum.append(["Average Dropout Prob", summary.get("average_dropout_probability", "")])

        out = io.BytesIO()
        wb.save(out)
        return (
            out.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{stem}.xlsx",
        )

    # pdf
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=1.4 * cm,
        rightMargin=1.4 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title=f"EduPredict Bulk Report - {job['module']}",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#1F3A5F")
    cell_st = ParagraphStyle("b_cell", parent=styles["Normal"], fontSize=7.5, leading=9.5)
    head_st = ParagraphStyle("b_head", parent=styles["Normal"], fontSize=7.5, leading=9.5, textColor=colors.white)

    summary = job.get("summary") or {}
    story: list[Any] = [
        Paragraph(escape(f"EduPredict — {job['module'].replace('_', ' ').title()} Batch Report (#{batch_id})"), styles["Title"]),
        Paragraph(
            escape(
                f"File: {job['original_filename']} | Model: {job.get('model_version') or 'N/A'} | "
                f"Total: {job['total_records']} | Succeeded: {job['succeeded_records']} | Failed: {job['failed_records']}"
            ),
            styles["Normal"],
        ),
        Spacer(1, 10),
    ]
    if job["module"] == "dropout_prediction":
        story.append(
            Paragraph(
                escape(
                    f"Risk Summary — High: {summary.get('high_risk_students', 0)}, "
                    f"Medium: {summary.get('medium_risk_students', 0)}, "
                    f"Low: {summary.get('low_risk_students', 0)}, "
                    f"Avg Probability: {round((summary.get('average_dropout_probability') or 0) * 100, 2)}%"
                ),
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 8))

    max_pdf_rows = 300
    display_rows = table_rows[:max_pdf_rows]
    # Trim ultra-wide columns cleanly for PDF layout
    trim_cols = min(len(headers), 8)
    pdf_matrix = [[Paragraph(escape(str(h)), head_st) for h in headers[:trim_cols]]]
    for r in display_rows:
        pdf_matrix.append([Paragraph(escape(str(v)[:60]), cell_st) for v in r[:trim_cols]])

    tbl = Table(pdf_matrix, repeatRows=1)
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
        ])
    )
    story.append(tbl)
    if len(table_rows) > max_pdf_rows:
        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                f"Showing first {max_pdf_rows} of {len(table_rows)} records in PDF view. Export CSV or Excel for the complete table.",
                styles["Italic"],
            )
        )
    doc.build(story)
    return buf.getvalue(), "application/pdf", f"{stem}.pdf"


# ---------------------------------------------------------------------------
# Sample CSV & Excel templates generator
# ---------------------------------------------------------------------------
def build_module_template(template_key: str, fmt: str = "csv") -> tuple[bytes, str, str]:
    """Generate real CSV or Excel templates matching exact model/marksheet schemas."""
    if template_key == "pdf_intelligence":
        columns = ["student_id", "student_name", "course", "semester", "subject", "code", "marks_obtained", "max_marks", "grade", "attendance", "sgpa"]
        rows = [
            ["1SI23CS045", "Asha Rao", "B.E. Computer Science", 3, "Data Structures", "CS301", 82, 100, "A+", 88, 8.1],
            ["1SI23CS045", "Asha Rao", "B.E. Computer Science", 3, "Discrete Mathematics", "MA301", 69, 100, "B+", 88, 8.1],
            ["1SI23CS046", "Karthik S", "B.E. Computer Science", 3, "Data Structures", "CS301", 44, 100, "C", 72, 5.9],
            ["1SI23CS046", "Karthik S", "B.E. Computer Science", 3, "Discrete Mathematics", "MA301", 31, 100, "F", 72, 5.9],
        ]
        stem = "edupredict_marksheet_bulk_template"
    elif template_key == "dropout_prediction":
        schema = get_prediction_features()
        req = schema.get("required_features", [])
        sample = schema.get("smoke_test_sample") or {}
        row1 = [
            "1SI23CS045",
            "Asha Rao",
            "Computer Science",
            1,
            *[sample.get(f, 0) for f in req],
        ]
        # Second contrasting high-risk illustrative row
        high_sample = dict(sample)
        high_sample.update({
            "Debtor": 1,
            "Tuition fees up to date": 0,
            "Scholarship holder": 0,
            "Age at enrollment": 27,
            "Curricular units 1st sem (approved)": 0,
            "Curricular units 1st sem (grade)": 0.0,
        })
        row2 = [
            "1SI23CS046",
            "Karthik S",
            "Computer Science",
            1,
            *[high_sample.get(f, 0) for f in req],
        ]
        columns = ["student_id", "student_name", "department", "semester", *req]
        rows = [row1, row2]
        stem = "edupredict_dropout_bulk_template"
    elif template_key in ("academic_prediction", "academic_prediction_early", "academic_prediction_midterm"):
        fset = "midterm" if template_key == "academic_prediction_midterm" else "early"
        acad = get_academic_schema()
        spec = acad.get("tracks", {}).get("math", {}).get("feature_sets", {}).get(fset, {})
        req = spec.get("features", [])
        sample = spec.get("sample_test_row") or {}
        row1 = ["1SI23CS045", "Asha Rao", "Mathematics", 1, *[sample.get(f, "") for f in req]]
        row2_sample = dict(sample)
        row2_sample.update({"failures": 2, "absences": 14, "studytime": 1})
        if "G1" in row2_sample:
            row2_sample["G1"] = 7
        if "G2" in row2_sample:
            row2_sample["G2"] = 6
        row2 = ["1SI23CS046", "Karthik S", "Mathematics", 1, *[row2_sample.get(f, "") for f in req]]
        columns = ["student_id", "student_name", "department", "semester", *req]
        rows = [row1, row2]
        stem = f"edupredict_academic_{fset}_bulk_template"
    else:
        raise ValueError(f"Unknown template '{template_key}'.")

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(columns)
        for r in rows:
            writer.writerow(r)
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", f"{stem}.csv"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Template"
    ws.append(columns)
    for r in rows:
        ws.append(r)
    out = io.BytesIO()
    wb.save(out)
    return (
        out.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        f"{stem}.xlsx",
    )


def ensure_static_templates() -> list[str]:
    """Write ready-to-use CSV & Excel templates into data/templates/."""
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for key in ("pdf_intelligence", "dropout_prediction", "academic_prediction_early", "academic_prediction_midterm"):
        for fmt in ("csv", "xlsx"):
            content, _, fname = build_module_template(key, fmt=fmt)
            out_path = TEMPLATES_DIR / fname
            out_path.write_bytes(content)
            written.append(fname)
    return written
