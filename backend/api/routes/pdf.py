import json
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.database.connection import get_connection
from backend.services.pdf_service import (
    _resolve_upload_path,
    analyze_uploaded_pdf,
    batch_predict_from_records,
    build_extraction_analysis_pdf,
    import_extracted_records,
    validate_edited_extraction,
)

router = APIRouter(tags=["PDF Intelligence"])


class PdfValidateRequest(BaseModel):
    info: dict[str, Any] = Field(default_factory=dict)
    subjects: list[dict[str, Any]] = Field(default_factory=list)


class PdfImportRequest(BaseModel):
    document_id: int | None = None
    target_student_db_id: int | None = None
    create_new_student: bool = False
    info: dict[str, Any] = Field(default_factory=dict)
    subjects: list[dict[str, Any]] = Field(default_factory=list)


@router.post("/pdf/analyze")
async def analyze_pdf(
    file: UploadFile = File(...),
    use_ocr: bool = Form(default=False),
):
    file_bytes = await file.read()
    result = analyze_uploaded_pdf(
        file_bytes=file_bytes,
        filename=file.filename or "upload.pdf",
        use_ocr=use_ocr,
    )
    return result


@router.post("/pdf/validate")
def validate_pdf_data(payload: PdfValidateRequest):
    return validate_edited_extraction(payload.info, payload.subjects)


@router.post("/pdf/import")
def import_pdf_data(payload: PdfImportRequest):
    result = import_extracted_records(
        document_id=payload.document_id,
        target_student_db_id=payload.target_student_db_id,
        create_new_student=payload.create_new_student,
        info=payload.info,
        subjects=payload.subjects,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=422, detail=result.get("error", "Import failed."))
    return result


@router.post("/pdf/batch-predict")
def batch_predict_pdf_rows(records: list[dict[str, Any]] = Body(...)):
    return batch_predict_from_records(records)


@router.get("/pdf/documents")
def list_uploaded_documents():
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, filename, processing_status, file_size, mime_type,
                   extraction_method, records_extracted, created_at
            FROM uploaded_documents
            ORDER BY id DESC
            LIMIT 50
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows], "total": len(rows)}


@router.get("/pdf/documents/{document_id}/report")
def download_pdf_analysis_report(
    document_id: int,
    format: str = Query(default="pdf", pattern="^(pdf|json)$"),
):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM uploaded_documents WHERE id = ?",
            (document_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Uploaded document not found.")

    row_dict = dict(row)
    if format == "json":
        summary = json.loads(row_dict.get("summary_json") or "{}")
        return {
            "document_id": row_dict["id"],
            "filename": row_dict["filename"],
            "processing_status": row_dict["processing_status"],
            "extraction_method": row_dict["extraction_method"],
            "quality_report": summary.get("quality_report", {}),
        }

    pdf_bytes = build_extraction_analysis_pdf(row_dict)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="edupredict_pdf_analysis_{document_id}.pdf"'
        },
    )


@router.delete("/pdf/documents/{document_id}")
def delete_uploaded_document(document_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, summary_json FROM uploaded_documents WHERE id = ?",
            (document_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Uploaded document not found.")

        summary = json.loads(row["summary_json"] or "{}")
        stored_filename = summary.get("stored_filename")
        if stored_filename:
            try:
                path = _resolve_upload_path(stored_filename)
                if path.exists():
                    path.unlink()
            except Exception:
                pass

        connection.execute("DELETE FROM uploaded_documents WHERE id = ?", (document_id,))

    return {"message": "Document deleted successfully.", "deleted_id": document_id}
