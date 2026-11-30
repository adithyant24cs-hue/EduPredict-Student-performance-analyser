import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from backend.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EDUPREDICT_DATA_DIR", str(tmp_path))
    with TestClient(app) as c:
        yield c


def test_full_educator_workflow_end_to_end(client):
    # 1. Production React bundle served at root
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert "EduPredict" in root_res.text

    # 2. Extract and import PDF marksheet into a new student
    pdf_path = ROOT / "tests" / "sample_pdfs" / "sample_1_standard_table.pdf"
    extracted = client.post(
        "/api/pdf/analyze",
        files={"file": ("asha_sem3.pdf", pdf_path.read_bytes(), "application/pdf")},
    ).json()
    assert extracted["ok"] is True

    imported = client.post(
        "/api/pdf/import",
        json={
            "document_id": extracted["document_id"],
            "create_new_student": True,
            "info": extracted["info"],
            "subjects": extracted["subjects"],
        },
    ).json()
    assert imported["ok"] is True
    student_id = imported["student"]["id"]

    # 3. Verify analytics & recommendations work on imported records
    perf = client.get(f"/api/analytics/performance/{student_id}").json()
    assert perf["ok"] is True and perf["num_subjects"] == 5

    # 4. Run high-risk dropout prediction for the student
    smoke = client.get("/api/predictions/schema").json()["smoke_test_sample"]
    high_risk_payload = dict(smoke)
    high_risk_payload.update(
        {
            "Debtor": 1,
            "Tuition fees up to date": 0,
            "Curricular units 1st sem (approved)": 0,
            "Curricular units 1st sem (grade)": 0,
        }
    )
    pred = client.post(f"/api/predictions/dropout?student_id={student_id}", json=high_risk_payload).json()
    assert pred["ok"] is True and pred["risk_level"] == "High"

    # 5. Verify dashboard, insights, history, notifications, and PDF report
    dash = client.get("/api/dashboard/summary").json()
    assert dash["total_students"] == 1
    assert dash["high_risk_students"] == 1

    insights = client.get("/api/insights/overview").json()
    assert len(insights["students_requiring_attention"]) == 1

    notifs = client.get("/api/notifications").json()
    assert any("High dropout risk" in n["title"] for n in notifs["items"])

    report_pdf = client.get(f"/api/reports/student/{student_id}")
    assert report_pdf.status_code == 200 and report_pdf.content.startswith(b"%PDF")
