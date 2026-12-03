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


def test_health_and_about(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"
    assert h.json()["database"] == "connected"

    a = client.get("/api/about")
    assert a.status_code == 200
    assert a.json()["name"] == "EduPredict"
    assert len(a.json()["research_references"]) >= 2


def test_student_crud_and_validation(client):
    # Create
    r1 = client.post(
        "/api/students",
        json={
            "student_id": "1SI23CS101",
            "student_name": "Asha Rao",
            "department": "Computer Science",
            "semester": 3,
            "email": "asha@edu.in",
        },
    )
    assert r1.status_code == 201
    sid = r1.json()["student"]["id"]

    # Duplicate student_id -> 409
    dup = client.post(
        "/api/students",
        json={"student_id": "1SI23CS101", "student_name": "Duplicate"},
    )
    assert dup.status_code == 409

    # Invalid email -> 422
    bad_email = client.post(
        "/api/students",
        json={"student_id": "S2", "student_name": "Test", "email": "not-an-email"},
    )
    assert bad_email.status_code == 422

    # List + filter + detail + update + export + delete
    lst = client.get("/api/students", params={"search": "Asha", "department": "Computer Science"})
    assert lst.status_code == 200 and lst.json()["total"] == 1

    det = client.get(f"/api/students/{sid}")
    assert det.status_code == 200 and det.json()["student"]["student_id"] == "1SI23CS101"

    upd = client.put(f"/api/students/{sid}", json={"semester": 4})
    assert upd.status_code == 200 and upd.json()["student"]["semester"] == 4

    exp = client.get("/api/students/export")
    assert exp.status_code == 200 and "1SI23CS101" in exp.text

    dele = client.delete(f"/api/students/{sid}")
    assert dele.status_code == 200
    assert client.get(f"/api/students/{sid}").status_code == 404

    # Bulk delete all students with cascade & empty idempotency
    s_a = client.post("/api/students", json={"student_id": "DEL_A", "student_name": "Student A"}).json()["student"]["id"]
    client.post("/api/students", json={"student_id": "DEL_B", "student_name": "Student B"})
    client.post(f"/api/analytics/records/{s_a}", json={"semester": 1, "subject": "Math", "marks": 80, "max_marks": 100})

    del_all = client.delete("/api/students")
    assert del_all.status_code == 200
    assert del_all.json()["deleted_count"] == 2
    assert client.get("/api/students").json()["total"] == 0

    del_empty = client.delete("/api/students")
    assert del_empty.status_code == 200
    assert del_empty.json()["deleted_count"] == 0


def test_dropout_prediction_and_history(client):
    sch = client.get("/api/predictions/schema")
    assert sch.status_code == 200 and sch.json()["total_features"] == 20
    smoke = sch.json()["smoke_test_sample"]

    # Incomplete refused
    missing = client.post("/api/predictions/dropout", json={"Age at enrollment": 19})
    assert missing.status_code == 200 and missing.json()["ok"] is False
    assert len(missing.json()["missing_features"]) == 19

    # Valid linked prediction
    sid = client.post("/api/students", json={"student_id": "P10", "student_name": "Kiran"}).json()["student"]["id"]
    p1 = client.post(f"/api/predictions/dropout?student_id={sid}", json=smoke)
    assert p1.status_code == 200 and p1.json()["ok"] is True
    assert p1.json()["risk_level"] == "Low"
    assert abs(p1.json()["dropout_probability"] - 0.0619264) < 1e-5

    # High risk prediction preserved alongside Low risk
    high = dict(smoke)
    high.update({"Debtor": 1, "Tuition fees up to date": 0, "Curricular units 1st sem (approved)": 0, "Curricular units 1st sem (grade)": 0})
    p2 = client.post(f"/api/predictions/dropout?student_id={sid}", json=high)
    assert p2.status_code == 200 and p2.json()["risk_level"] == "High"

    hist = client.get("/api/predictions/history")
    assert hist.status_code == 200 and hist.json()["total"] == 2

    # Dashboard uses latest prediction per student (1 student assessed, High risk)
    dash = client.get("/api/dashboard/summary").json()
    assert dash["students_with_predictions"] == 1
    assert dash["high_risk_students"] == 1
    assert dash["low_risk_students"] == 0
    assert dash["total_predictions"] == 2


def test_academic_records_and_recommendations(client):
    sid = client.post("/api/students", json={"student_id": "A10", "student_name": "Neha"}).json()["student"]["id"]

    # Marks > max_marks rejected
    bad = client.post(f"/api/analytics/records/{sid}", json={"semester": 1, "subject": "Math", "marks": 110, "max_marks": 100})
    assert bad.status_code == 422

    r1 = client.post(f"/api/analytics/records/{sid}", json={"semester": 1, "subject": "Math", "marks": 35, "max_marks": 100, "attendance": 65})
    r2 = client.post(f"/api/analytics/records/{sid}", json={"semester": 2, "subject": "Physics", "marks": 82, "max_marks": 100, "attendance": 85})
    assert r1.status_code == 201 and r2.status_code == 201

    perf = client.get(f"/api/analytics/performance/{sid}")
    assert perf.status_code == 200 and perf.json()["ok"] is True
    assert perf.json()["attendance"]["value"] == 75.0
    assert perf.json()["trend"] == "improving"

    rec = client.get(f"/api/recommendations/{sid}", params={"hours_per_week": 10})
    assert rec.status_code == 200 and rec.json()["ok"] is True
    assert len(rec.json()["weekly_study_plan"]) == 1

    del_rec = client.delete(f"/api/analytics/records/{r2.json()['record']['id']}")
    assert del_rec.status_code == 200


def test_pdf_and_dataset_and_reports(client):
    fake = ROOT / "tests" / "sample_pdfs" / "sample_7_not_a_pdf.pdf"
    good = ROOT / "tests" / "sample_pdfs" / "sample_1_standard_table.pdf"

    assert client.post("/api/pdf/analyze", files={"file": ("bad.pdf", fake.read_bytes(), "application/pdf")}).json()["ok"] is False

    ok_res = client.post("/api/pdf/analyze", files={"file": ("good.pdf", good.read_bytes(), "application/pdf")}).json()
    assert ok_res["ok"] is True and len(ok_res["subjects"]) == 5

    imp = client.post("/api/pdf/import", json={"document_id": ok_res["document_id"], "create_new_student": True, "info": ok_res["info"], "subjects": ok_res["subjects"]})
    assert imp.status_code == 200 and imp.json()["imported_count"] == 5

    assert client.get(f"/api/pdf/documents/{ok_res['document_id']}/report").content.startswith(b"%PDF")
    assert client.delete(f"/api/pdf/documents/{ok_res['document_id']}").status_code == 200

    # Datasets
    ds = client.get("/api/datasets").json()
    assert ds["total"] >= 3
    up = client.post("/api/datasets/upload", files={"file": ("x.csv", b"a,b,y\n1,2,0\n3,4,1\n", "text/csv")})
    assert up.status_code == 201
    assert client.delete(f"/api/datasets/{up.json()['id']}").status_code == 200

    # Reports & Model Evaluation
    assert client.get("/api/reports/institutional?format=pdf").content.startswith(b"%PDF")
    assert client.get("/api/reports/model?format=csv").status_code == 200


def test_academic_predictions_do_not_zero_out_dropout_reports_or_dashboard(client):
    smoke = client.get("/api/predictions/schema").json()["smoke_test_sample"]
    s1 = client.post("/api/students", json={"student_id": "RPT_H1", "student_name": "Risk High"}).json()["student"]["id"]
    s2 = client.post("/api/students", json={"student_id": "RPT_L1", "student_name": "Risk Low"}).json()["student"]["id"]

    high = dict(smoke)
    high.update({"Debtor": 1, "Tuition fees up to date": 0, "Curricular units 1st sem (approved)": 0, "Curricular units 1st sem (grade)": 0})
    assert client.post(f"/api/predictions/dropout?student_id={s1}", json=high).json()["risk_level"] == "High"
    assert client.post(f"/api/predictions/dropout?student_id={s2}", json=smoke).json()["risk_level"] == "Low"

    # Insert subsequent academic predictions directly into SQLite (mimicking Academic Bulk batch save)
    from backend.database.connection import get_connection
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO predictions (student_id, risk_score, risk_level, model_version, prediction_type) VALUES (?, ?, ?, ?, 'academic')",
            (s1, 0.35, "At Risk", "marksheet-cohort-evaluator-1.0"),
        )
        conn.execute(
            "INSERT INTO predictions (student_id, risk_score, risk_level, model_version, prediction_type) VALUES (?, ?, ?, ?, 'academic')",
            (s2, 0.72, "On Track", "marksheet-cohort-evaluator-1.0"),
        )

    dash = client.get("/api/dashboard/summary").json()
    assert dash["students_with_predictions"] == 2
    assert dash["high_risk_students"] == 1
    assert dash["low_risk_students"] == 1
    assert dash["academic_assessed"] == 2

    students = client.get("/api/students").json()["items"]
    risks_by_code = {row["student_id"]: row["latest_risk_level"] for row in students}
    assert risks_by_code["RPT_H1"] == "High"
    assert risks_by_code["RPT_L1"] == "Low"

    inst_csv = client.get("/api/reports/institutional?format=csv")
    assert inst_csv.status_code == 200
    assert "High" in inst_csv.text and "Low" in inst_csv.text
    assert "At Risk" in inst_csv.text and "On Track" in inst_csv.text

    inst_pdf = client.get("/api/reports/institutional?format=pdf").content
    assert inst_pdf.startswith(b"%PDF")
    import pymupdf
    with pymupdf.open(stream=inst_pdf, filetype="pdf") as doc:
        full_text = "\n".join(page.get_text("text") for page in doc)
    assert "Students Assessed (Latest Dropout Prediction) 2" in " ".join(full_text.split())
    assert "High Risk Students (>=40%) 1" in " ".join(full_text.split())
    assert "Low Risk Students (<20%) 1" in " ".join(full_text.split())
    assert client.get("/api/models/evaluation").json()["dropout_model"]["evaluation"]["n_test_verified"] == 885


def test_academic_performance_prediction_and_settings(client):
    sch = client.get("/api/academic-prediction/schema").json()
    row = sch["tracks"]["math"]["feature_sets"]["early"]["sample_test_row"]
    pred = client.post("/api/academic-prediction/predict?subject=math&feature_set=early", json=row).json()
    assert pred["ok"] is True and 0 <= pred["predicted_g3"] <= 20

    upd = client.put("/api/settings", json={"settings": {"theme": "light", "pass_percentage": "42"}})
    assert upd.status_code == 200 and upd.json()["settings"]["theme"] == "light"
    bad = client.put("/api/settings", json={"settings": {"theme": "neon"}})
    assert bad.status_code == 422


def test_install_status_and_installer_download(client, tmp_path, monkeypatch):
    missing_path = tmp_path / "nonexistent.exe"
    monkeypatch.setenv("EDUPREDICT_INSTALLER_PATH", str(missing_path))
    st = client.get("/api/system/install-status")
    assert st.status_code == 200
    assert st.json()["installer_available"] is False
    assert client.get("/api/system/installer/download").status_code == 404

    fake_setup = tmp_path / "EduPredict-Setup-1.0.0.exe"
    fake_setup.write_bytes(b"MZ-test-installer")
    monkeypatch.setenv("EDUPREDICT_INSTALLER_PATH", str(fake_setup))
    st2 = client.get("/api/system/install-status")
    assert st2.status_code == 200 and st2.json()["installer_available"] is True
    dl = client.get("/api/system/installer/download")
    assert dl.status_code == 200 and dl.content == b"MZ-test-installer"

    monkeypatch.setenv("EDUPREDICT_DESKTOP_MODE", "1")
    st3 = client.get("/api/system/install-status")
    assert st3.json()["running_in_desktop"] is True

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    st4 = client.get("/api/system/install-status")
    assert st4.json()["is_installed"] is True

    # Verify pre-migration backup exists after app startup on an existing DB
    from backend.database.migrations import run_migrations
    run_migrations()
    assert (tmp_path / "edupredict.backup.db").exists()
