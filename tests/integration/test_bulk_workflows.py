"""Comprehensive integration tests for Bulk Upload & Batch Analysis across all three modules."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from app.predictor import load_metadata  # noqa: E402
from backend.database.connection import get_connection  # noqa: E402
from backend.main import app  # noqa: E402
from tests import pdf_samples  # noqa: E402


@pytest.fixture()
def bulk_client(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUPREDICT_DATA_DIR", str(tmp_path))
    with TestClient(app) as c:
        yield c


def _build_multi_student_pdf_bytes() -> bytes:
    """Create a 2-page PDF containing two separate students with marksheets."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)

    # Page 1: Student 1
    lines_p1 = [
        "Sample Institute Marksheet",
        "Student Name: Asha Rao",
        "USN: 1SI23CS045",
        "Semester: 1",
        "Mathematics 84 100",
        "Physics 76 100",
        "Attendance: 88%",
    ]
    y = 780
    for line in lines_p1:
        pdf.drawString(60, y, line)
        y -= 24
    pdf.showPage()

    # Page 2: Student 2
    lines_p2 = [
        "Sample Institute Marksheet",
        "Student Name: Vikram Menon",
        "USN: 1SI23CS099",
        "Semester: 1",
        "Mathematics 42 100",
        "Physics 33 100",
        "Attendance: 69%",
    ]
    y = 780
    for line in lines_p2:
        pdf.drawString(60, y, line)
        y -= 24
    pdf.save()
    return buf.getvalue()


def test_limits_and_templates_endpoints(bulk_client):
    lim = bulk_client.get("/api/batches/limits")
    assert lim.status_code == 200
    data = lim.json()
    assert data["max_rows"] >= 1000
    assert ".xlsx" in data["supported_extensions"]

    for key in ("pdf_intelligence", "dropout_prediction", "academic_prediction_early", "academic_prediction_midterm"):
        csv_res = bulk_client.get(f"/api/batches/templates/{key}?format=csv")
        assert csv_res.status_code == 200
        assert "student_id" in csv_res.text

        xlsx_res = bulk_client.get(f"/api/batches/templates/{key}?format=xlsx")
        assert xlsx_res.status_code == 200
        assert xlsx_res.content[:2] == b"PK"


def test_pdf_intelligence_bulk_multi_student_multi_file_excel_csv_and_edits(bulk_client):
    # 1. Single PDF (1 student)
    single_res = bulk_client.post(
        "/api/batches/pdf_intelligence/stage",
        files=[("files", ("01_ruled_table.pdf", pdf_samples.ruled_table_pdf(), "application/pdf"))],
        data={"use_ocr": "false"},
    )
    assert single_res.status_code == 200
    assert single_res.json()["total_records"] == 1

    # 2. Multi-student PDF (2 students in one PDF)
    multi_res = bulk_client.post(
        "/api/batches/pdf_intelligence/stage",
        files=[("files", ("two_students.pdf", _build_multi_student_pdf_bytes(), "application/pdf"))],
        data={"use_ocr": "false"},
    )
    assert multi_res.status_code == 200
    multi_job = multi_res.json()
    assert multi_job["total_records"] == 2
    assert multi_job["summary"]["total_pages"] == 2

    # Import validated records synchronously
    start_res = bulk_client.post(
        f"/api/batches/{multi_job['id']}/start",
        json={"synchronous": True},
    )
    assert start_res.status_code == 200
    assert start_res.json()["succeeded_records"] == 2

    # Verify students & academic_records were persisted
    st_list = bulk_client.get("/api/students").json()
    codes = {s["student_id"] for s in st_list["items"]}
    assert {"1SI23CS045", "1SI23CS099"}.issubset(codes)

    # 3. Multiple files: valid PDF + corrupt PDF + valid Excel marksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["student_id", "student_name", "course", "semester", "subject", "marks_obtained", "max_marks", "attendance"])
    ws.append(["1SI23CS201", "Meena Iyer", "CSE", 2, "Algorithms", 85, 100, 91])
    ws.append(["1SI23CS202", "", "CSE", 2, "Algorithms", 72, 100, 84])  # missing student name -> needs_review
    ws.append(["1SI23CS201", "Meena Iyer", "CSE", 2, "Databases", 78, 100, 91])  # grouped into student 1SI23CS201
    xl_buf = io.BytesIO()
    wb.save(xl_buf)

    combo = bulk_client.post(
        "/api/batches/pdf_intelligence/stage",
        files=[
            ("files", ("01_ruled_table.pdf", pdf_samples.ruled_table_pdf(), "application/pdf")),
            ("files", ("bad.pdf", b"not actually a pdf", "application/pdf")),
            ("files", ("marks.xlsx", xl_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")),
        ],
    )
    assert combo.status_code == 200
    cjob = combo.json()
    assert cjob["summary"]["total_files"] == 3
    assert len(cjob["summary"]["failed_files"]) == 1
    assert cjob["failed_records"] >= 1

    # Inline edit the missing-name item and verify export works
    items_res = bulk_client.get(f"/api/batches/{cjob['id']}/items").json()["items"]
    review_item = next(i for i in items_res if i["student_code"] == "1SI23CS202")
    patched = bulk_client.patch(
        f"/api/batches/{cjob['id']}/items/{review_item['id']}",
        json={"fields": {"student_name": "Corrected Name"}, "info": {"student_name": "Corrected Name"}},
    )
    assert patched.status_code == 200
    assert patched.json()["student_name"] == "Corrected Name"

    exp_failed = bulk_client.get(f"/api/batches/{cjob['id']}/export?format=csv&scope=failed")
    assert exp_failed.status_code == 200
    assert "bad.pdf" in exp_failed.text or "signature" in exp_failed.text.lower()


def test_dropout_bulk_strict_schema_large_chunked_batch_persistence_and_retry(bulk_client):
    # 1. Verify marksheet PDF is explicitly rejected for Dropout Prediction
    rej = bulk_client.post(
        "/api/batches/dropout_prediction/stage",
        files=[("files", ("marks.pdf", pdf_samples.ruled_table_pdf(), "application/pdf"))],
    )
    assert rej.status_code == 200
    rej_job = rej.json()
    assert rej_job["config"]["compatibility"]["compatible"] is False
    assert len(rej_job["config"]["compatibility"]["missing_features"]) >= 19
    assert "Marital status" in rej_job["config"]["compatibility"]["missing_features"]

    blocked_start = bulk_client.post(f"/api/batches/{rej_job['id']}/start", json={"synchronous": True})
    assert blocked_start.status_code == 400

    # 2. Large chunked CSV batch (520 students > 250 chunk size) + 1 invalid row
    meta = load_metadata()
    req_features = meta["features"]
    sample_row = meta["smoke_test"]["row"]

    csv_buf = io.StringIO()
    import csv
    writer = csv.writer(csv_buf)
    writer.writerow(["student_id", "student_name", "department", "semester", *req_features])
    for i in range(520):
        row = dict(sample_row)
        if i % 3 == 0:
            row["Debtor"] = 1
            row["Tuition fees up to date"] = 0
            row["Curricular units 1st sem (approved)"] = 0
            row["Curricular units 1st sem (grade)"] = 0.0
        if i == 5:
            row["Marital status"] = 999  # invalid code -> must fail isolated row without crashing batch
        writer.writerow([f"BLK_{i:04d}", f"Student {i}", "Engineering", 1, *[row[f] for f in req_features]])

    staged = bulk_client.post(
        "/api/batches/dropout_prediction/stage",
        files=[("files", ("large_cohort.csv", csv_buf.getvalue().encode("utf-8"), "text/csv"))],
    )
    assert staged.status_code == 200
    job = staged.json()
    assert job["total_records"] == 520
    assert job["failed_records"] == 1
    assert job["config"]["compatibility"]["compatible"] is True

    done = bulk_client.post(
        f"/api/batches/{job['id']}/start",
        json={"synchronous": True, "save_predictions": True, "create_missing_students": True},
    )
    assert done.status_code == 200
    djson = done.json()
    assert djson["succeeded_records"] == 519
    assert djson["failed_records"] == 1
    assert djson["status"] == "completed_with_errors"
    assert djson["summary"]["high_risk_students"] > 0
    assert djson["summary"]["low_risk_students"] > 0

    # Verify DB persistence count = 519 (no duplicates yet)
    with get_connection() as conn:
        pred_count = conn.execute("SELECT COUNT(*) FROM predictions WHERE model_version = 'sem1-logistic-regression'").fetchone()[0]
    assert pred_count == 519

    # Fix the failed row (BLK_0005) and retry ONLY failed rows; count must become 520, not 1039
    failed_items = bulk_client.get(f"/api/batches/{job['id']}/items?status=failed").json()["items"]
    assert len(failed_items) == 1
    fix_res = bulk_client.patch(
        f"/api/batches/{job['id']}/items/{failed_items[0]['id']}",
        json={"fields": {"Marital status": 1}},
    )
    assert fix_res.status_code == 200

    retried = bulk_client.post(
        f"/api/batches/{job['id']}/retry",
        json={"synchronous": True, "save_predictions": True, "create_missing_students": True},
    )
    assert retried.status_code == 200
    assert retried.json()["succeeded_records"] == 520
    assert retried.json()["failed_records"] == 0

    with get_connection() as conn:
        pred_count_after = conn.execute("SELECT COUNT(*) FROM predictions WHERE model_version = 'sem1-logistic-regression'").fetchone()[0]
    assert pred_count_after == 520

    # Exports (CSV, XLSX, PDF)
    for fmt in ("csv", "xlsx", "pdf"):
        exp = bulk_client.get(f"/api/batches/{job['id']}/export?format={fmt}")
        assert exp.status_code == 200
        assert len(exp.content) > 100


def test_academic_prediction_bulk_uci_and_marksheet_analysis_and_security(bulk_client):
    # 1. UCI template CSV upload + batch forecasting
    tmpl = bulk_client.get("/api/batches/templates/academic_prediction_midterm?format=csv")
    assert tmpl.status_code == 200

    staged = bulk_client.post(
        "/api/batches/academic_prediction/stage",
        files=[("files", ("uci_midterm.csv", tmpl.content, "text/csv"))],
        data={"academic_subject": "math", "academic_feature_set": "midterm"},
    )
    assert staged.status_code == 200
    job = staged.json()
    assert job["config"]["compatibility"]["mode"] == "uci_model"

    run_uci = bulk_client.post(f"/api/batches/{job['id']}/start", json={"synchronous": True})
    assert run_uci.status_code == 200
    assert run_uci.json()["succeeded_records"] == 2
    uci_items = bulk_client.get(f"/api/batches/{job['id']}/items").json()["items"]
    assert uci_items[0]["result"]["predicted_g3"] is not None

    # 2. Marksheet PDF cohort uploaded to Academic Prediction -> runs honest marksheet evaluation (predicted_g3 = None)
    staged_pdf = bulk_client.post(
        "/api/batches/academic_prediction/stage",
        files=[("files", ("two_students.pdf", _build_multi_student_pdf_bytes(), "application/pdf"))],
    )
    assert staged_pdf.status_code == 200
    pdf_job = staged_pdf.json()
    assert pdf_job["config"]["compatibility"]["mode"] == "marksheet_analysis"

    run_pdf = bulk_client.post(f"/api/batches/{pdf_job['id']}/start", json={"synchronous": True})
    assert run_pdf.status_code == 200
    assert run_pdf.json()["succeeded_records"] == 2
    pdf_items = bulk_client.get(f"/api/batches/{pdf_job['id']}/items").json()["items"]
    assert pdf_items[0]["result"]["predicted_g3"] is None
    assert pdf_items[0]["result"]["current_percentage"] == 80.0
    assert len(pdf_items[0]["result"]["recommendations"]) >= 1

    # 3. Security test: spoofed binary disguised as CSV is rejected cleanly
    bad_sec = bulk_client.post(
        "/api/batches/dropout_prediction/stage",
        files=[("files", ("../../evil.csv", b"MZ\x00\x00binarypayload", "text/csv"))],
    )
    assert bad_sec.status_code == 200
    assert bad_sec.json()["failed_records"] == 1
    assert "binary" in bad_sec.json()["summary"]["failed_files"][0]["error"].lower()
