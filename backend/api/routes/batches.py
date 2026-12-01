from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.core.config import (
    BULK_CHUNK_SIZE,
    BULK_MAX_FILE_MB,
    BULK_MAX_FILES_PER_UPLOAD,
    BULK_MAX_PDF_PAGES,
    BULK_MAX_ROWS,
)
from backend.services.bulk_service import (
    build_module_template,
    cancel_batch_job,
    delete_batch_job,
    delete_staged_item,
    export_batch_results,
    get_batch_details,
    get_batch_item,
    get_batch_status,
    list_batch_history,
    list_batch_items,
    stage_bulk_upload,
    start_batch_job,
    update_batch_mapping,
    update_staged_item,
)

router = APIRouter(tags=["Bulk Batch Processing"])


class MappingUpdateRequest(BaseModel):
    column_mapping: dict[str, str] = Field(default_factory=dict)
    academic_subject: str | None = None
    academic_feature_set: str | None = None


class StartBatchRequest(BaseModel):
    selected_item_ids: list[int] | None = None
    save_predictions: bool = True
    create_missing_students: bool = True
    skip_duplicates: bool = True
    synchronous: bool = False


@router.get("/batches/limits")
def get_bulk_limits():
    """Return configured limits for large multi-student uploads."""
    return {
        "max_file_mb": BULK_MAX_FILE_MB,
        "max_files_per_upload": BULK_MAX_FILES_PER_UPLOAD,
        "max_rows": BULK_MAX_ROWS,
        "max_pdf_pages": BULK_MAX_PDF_PAGES,
        "chunk_size": BULK_CHUNK_SIZE,
        "supported_extensions": [".pdf", ".xlsx", ".xls", ".csv"],
    }


@router.get("/batches/templates/{template_key}")
def download_bulk_template(
    template_key: str,
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
):
    try:
        content, media_type, filename = build_module_template(template_key, fmt=format)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/batches/{module}/stage")
async def stage_bulk_files(
    module: str,
    files: list[UploadFile] = File(...),
    use_ocr: bool = Form(default=False),
    academic_subject: str = Form(default="math"),
    academic_feature_set: str = Form(default="early"),
):
    if not files:
        raise HTTPException(status_code=422, detail="Please attach at least one file.")
    file_tuples: list[tuple[str, bytes]] = []
    for f in files:
        raw_bytes = await f.read()
        file_tuples.append((f.filename or "upload", raw_bytes))
    try:
        return stage_bulk_upload(
            module=module,
            files=file_tuples,
            use_ocr=use_ocr,
            academic_subject=academic_subject,
            academic_feature_set=academic_feature_set,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.put("/batches/{batch_id}/mapping")
def update_mapping(batch_id: int, payload: MappingUpdateRequest):
    try:
        return update_batch_mapping(
            batch_id=batch_id,
            column_mapping=payload.column_mapping,
            academic_subject=payload.academic_subject,
            academic_feature_set=payload.academic_feature_set,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/batches/{batch_id}/items/{item_id}")
def edit_staged_batch_item(batch_id: int, item_id: int, updates: dict[str, Any] = Body(...)):
    try:
        return update_staged_item(batch_id, item_id, updates)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/batches/{batch_id}/items/{item_id}")
def remove_staged_batch_item(batch_id: int, item_id: int):
    try:
        return delete_staged_item(batch_id, item_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/batches/{batch_id}/start")
def start_batch(batch_id: int, payload: StartBatchRequest = Body(default=StartBatchRequest())):
    try:
        return start_batch_job(batch_id, options=payload.model_dump(), retry_failed_only=False)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/batches/{batch_id}/cancel")
def cancel_batch(batch_id: int):
    try:
        return cancel_batch_job(batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/batches/{batch_id}/retry")
def retry_batch_failed(batch_id: int, payload: StartBatchRequest = Body(default=StartBatchRequest())):
    try:
        return start_batch_job(batch_id, options=payload.model_dump(), retry_failed_only=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/batches")
def list_batches(
    module: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    return list_batch_history(module=module, limit=limit)


@router.get("/batches/{batch_id}")
def get_batch(batch_id: int):
    try:
        return get_batch_details(batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/batches/{batch_id}/status")
def batch_status(batch_id: int):
    try:
        return get_batch_status(batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/batches/{batch_id}/items")
def batch_items(
    batch_id: int,
    status: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    sort_by: str = Query(default="row_index"),
    sort_dir: str = Query(default="asc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return list_batch_items(
        batch_id=batch_id,
        status=status,
        risk_level=risk_level,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )


@router.get("/batches/{batch_id}/items/{item_id}")
def batch_item_detail(batch_id: int, item_id: int):
    try:
        return get_batch_item(batch_id, item_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/batches/{batch_id}/export")
def export_batch(
    batch_id: int,
    format: str = Query(default="csv", pattern="^(csv|xlsx|pdf)$"),
    scope: str = Query(default="all", pattern="^(all|succeeded|failed)$"),
):
    try:
        content, media_type, filename = export_batch_results(batch_id, fmt=format, scope=scope)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/batches/{batch_id}")
def remove_batch(batch_id: int):
    try:
        return delete_batch_job(batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
