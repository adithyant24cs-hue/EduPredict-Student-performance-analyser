from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.services.dataset_service import (
    clean_preview,
    delete_dataset,
    export_dataset_csv,
    get_dataset_preview,
    get_dataset_profile,
    list_datasets,
    split_preview,
    update_dataset_config,
    upload_dataset,
)

router = APIRouter(tags=["Datasets"])


class DatasetConfigUpdate(BaseModel):
    target_column: str | None = None
    description: str | None = None
    dataset_version: str | None = None


class CleanPreviewRequest(BaseModel):
    drop_duplicates: bool = True
    drop_missing_rows: bool = False


class SplitPreviewRequest(BaseModel):
    test_size: float = Field(default=0.2, ge=0.05, le=0.5)
    random_state: int = Field(default=42, ge=0, le=999999)
    stratify: bool = True


@router.get("/datasets")
def get_datasets():
    items = list_datasets()
    return {"items": items, "total": len(items)}


@router.post("/datasets/upload", status_code=201)
async def post_dataset_upload(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    description: str | None = Form(default=None),
    target_column: str | None = Form(default=None),
):
    content = await file.read()
    try:
        created = upload_dataset(
            file_bytes=content,
            filename=file.filename or "dataset.csv",
            name=name,
            description=description,
            target_column=target_column,
        )
        return {"message": "Dataset uploaded and profiled.", **created}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/preview")
def dataset_preview(
    dataset_id: int,
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    try:
        return get_dataset_preview(dataset_id, limit=limit, offset=offset)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/profile")
def dataset_profile(dataset_id: int):
    try:
        return get_dataset_profile(dataset_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/datasets/{dataset_id}/config")
def put_dataset_config(dataset_id: int, payload: DatasetConfigUpdate):
    try:
        return update_dataset_config(
            dataset_id,
            target_column=payload.target_column,
            description=payload.description,
            dataset_version=payload.dataset_version,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/datasets/{dataset_id}/clean-preview")
def post_clean_preview(dataset_id: int, payload: CleanPreviewRequest):
    try:
        return clean_preview(
            dataset_id,
            drop_duplicates=payload.drop_duplicates,
            drop_missing_rows=payload.drop_missing_rows,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/datasets/{dataset_id}/split-preview")
def post_split_preview(dataset_id: int, payload: SplitPreviewRequest):
    try:
        return split_preview(
            dataset_id,
            test_size=payload.test_size,
            random_state=payload.random_state,
            stratify=payload.stratify,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/export")
def get_dataset_export(dataset_id: int):
    try:
        filename, csv_text = export_dataset_csv(dataset_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/datasets/{dataset_id}")
def remove_dataset(dataset_id: int):
    try:
        delete_dataset(dataset_id)
        return {"message": "Dataset deleted successfully.", "deleted_id": dataset_id}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
