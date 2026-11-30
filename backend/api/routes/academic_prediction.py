from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query

from backend.services.academic_prediction_service import (
    get_academic_schema,
    predict_academic_performance,
)

router = APIRouter(tags=["Academic Prediction"])


@router.get("/academic-prediction/schema")
def academic_prediction_schema():
    try:
        return get_academic_schema()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/academic-prediction/predict")
def run_academic_prediction(
    subject: str = Query(default="math", pattern="^(math|portuguese)$"),
    feature_set: str = Query(default="early", pattern="^(early|midterm)$"),
    features: dict[str, Any] = Body(...),
):
    try:
        return predict_academic_performance(
            subject=subject,
            feature_set=feature_set,
            inputs=features,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
