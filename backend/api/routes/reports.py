from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from backend.database.connection import get_connection
from backend.services.report_service import (
    generate_dataset_analysis_report,
    generate_dropout_risk_report,
    generate_institutional_report,
    generate_model_performance_report,
    generate_student_pdf_report,
    list_generated_reports,
)

router = APIRouter(tags=["Reports"])


@router.get("/reports")
def get_reports_history():
    items = list_generated_reports()
    return {"items": items, "total": len(items)}


@router.get("/reports/student/{student_id}")
def download_student_report(student_id: int):
    try:
        filename, pdf_bytes = generate_student_pdf_report(student_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/{report_type}")
def download_system_report(
    report_type: str,
    format: str = Query(default="pdf", pattern="^(pdf|csv)$"),
):
    generators = {
        "institutional": generate_institutional_report,
        "dropout": generate_dropout_risk_report,
        "model": generate_model_performance_report,
        "dataset": generate_dataset_analysis_report,
    }
    fn = generators.get(report_type)
    if fn is None:
        raise HTTPException(
            status_code=404,
            detail="Unsupported report type. Choose institutional, dropout, model, or dataset.",
        )
    filename, content, media_type = fn(format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/reports/{report_id}")
def delete_report_log(report_id: int):
    with get_connection() as connection:
        existing = connection.execute("SELECT id FROM reports WHERE id = ?", (report_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Report record not found.")
        connection.execute("DELETE FROM reports WHERE id = ?", (report_id,))
    return {"message": "Report entry removed.", "deleted_id": report_id}
