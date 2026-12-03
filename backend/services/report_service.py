import csv
import io
import json
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.predictor import load_metadata
from app.report_generator import generate_report, report_filename
from backend.database.connection import get_connection
from backend.services.analytics_service import get_academic_summary
from backend.services.recommendation_service import get_recommendations

DISCLAIMER = (
    "Disclaimer: EduPredict reports provide statistical decision-support estimates based on "
    "stored institutional records and trained machine learning models. Human educators and "
    "counsellors must make all final academic decisions."
)


def _csv_safe(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


def _build_table_pdf(
    title: str,
    subtitle: str,
    sections: list[tuple[str, list[list[str]], list[float] | None]],
    notes: list[str],
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=title,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#1F3A5F")
    cell_style = ParagraphStyle("rep_cell", parent=styles["Normal"], fontSize=8.5, leading=11)
    head_style = ParagraphStyle(
        "rep_head", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.white
    )

    story: list[Any] = [
        Paragraph(escape(title), styles["Title"]),
        Paragraph(escape(subtitle), styles["Normal"]),
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | EduPredict Desktop",
            styles["Italic"],
        ),
        Spacer(1, 12),
    ]

    for sec_title, rows, col_widths in sections:
        story.append(Paragraph(escape(sec_title), styles["Heading2"]))
        if rows:
            formatted_rows = []
            for r_idx, r in enumerate(rows):
                st = head_style if r_idx == 0 else cell_style
                formatted_rows.append([Paragraph(escape(str(c)), st) for c in r])
            tbl = Table(formatted_rows, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), navy),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FB")]),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(tbl)
        else:
            story.append(Paragraph("No records available for this section.", styles["Normal"]))
        story.append(Spacer(1, 12))

    story.append(Paragraph("Methodology & Limitations", styles["Heading2"]))
    for note in notes:
        story.append(Paragraph(f"• {escape(note)}", styles["Normal"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(escape(DISCLAIMER), styles["Italic"]))

    doc.build(story)
    return buffer.getvalue()


def _log_report(student_id: int | None, report_type: str, title: str, fmt: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO reports (student_id, report_type, title, format, report_path)
            VALUES (?, ?, ?, ?, ?)
            """,
            (student_id, report_type, title, fmt, f"in-memory:{report_type}.{fmt}"),
        )


def generate_student_pdf_report(student_id: int) -> tuple[str, bytes]:
    analysis = get_academic_summary(student_id)
    if analysis.get("error") == "Student not found.":
        raise KeyError("Student not found.")

    st = analysis["student"]
    rec_res = get_recommendations(student_id)
    latest_pred = rec_res.get("latest_prediction")

    student_info = {
        "student_name": st.get("student_name"),
        "student_id": st.get("student_id"),
        "course": st.get("department"),
        "semester": st.get("semester"),
        "attendance": (analysis.get("attendance") or {}).get("value"),
    }

    # Reconstruct clean_df if academic records exist
    analysis_for_pdf = None
    if analysis.get("ok"):
        import pandas as pd

        analysis_for_pdf = dict(analysis)
        analysis_for_pdf["clean_df"] = pd.DataFrame(analysis.get("subject_details", []))
        if analysis.get("semester_summary") is not None:
            analysis_for_pdf["semester_summary"] = pd.DataFrame(analysis["semester_summary"])

    study_plan_df = None
    if rec_res.get("weekly_study_plan"):
        import pandas as pd

        study_plan_df = pd.DataFrame(rec_res["weekly_study_plan"])

    pdf_bytes = generate_report(
        student_info=student_info,
        analysis=analysis_for_pdf,
        prediction=latest_pred,
        recommendations=rec_res.get("recommendations"),
        study_plan=study_plan_df,
    )
    fname = report_filename(student_info)
    _log_report(student_id, "student", f"Student Report — {st.get('student_name')}", "pdf")
    return fname, pdf_bytes


def generate_institutional_report(fmt: str = "pdf") -> tuple[str, bytes, str]:
    with get_connection() as connection:
        students = connection.execute(
            """
            SELECT s.student_id, s.student_name, s.department, s.semester,
                   dp.risk_level AS dropout_risk_level,
                   dp.risk_score AS dropout_risk_score,
                   ap.risk_level AS academic_status,
                   ap.risk_score AS academic_score
            FROM students s
            LEFT JOIN (
                SELECT p.student_id, p.risk_score, p.risk_level
                FROM predictions p
                INNER JOIN (
                    SELECT student_id, MAX(id) AS latest_id
                    FROM predictions
                    WHERE COALESCE(prediction_type, 'dropout') = 'dropout'
                    GROUP BY student_id
                ) latest ON p.id = latest.latest_id
            ) dp ON dp.student_id = s.id
            LEFT JOIN (
                SELECT p.student_id, p.risk_score, p.risk_level
                FROM predictions p
                INNER JOIN (
                    SELECT student_id, MAX(id) AS latest_id
                    FROM predictions
                    WHERE prediction_type = 'academic'
                    GROUP BY student_id
                ) latest_ac ON p.id = latest_ac.latest_id
            ) ap ON ap.student_id = s.id
            ORDER BY s.id DESC
            """
        ).fetchall()

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(
            [
                "Student ID",
                "Name",
                "Department",
                "Semester",
                "Latest Dropout Risk Level",
                "Dropout Probability %",
                "Latest Academic Status",
                "Academic Score %",
            ]
        )
        for s in students:
            prob = f"{s['dropout_risk_score'] * 100:.2f}%" if s["dropout_risk_score"] is not None else ""
            acad_pct = f"{s['academic_score'] * 100:.2f}%" if s["academic_score"] is not None else ""
            w.writerow(
                [
                    _csv_safe(s["student_id"]),
                    _csv_safe(s["student_name"]),
                    _csv_safe(s["department"]),
                    s["semester"] or "",
                    _csv_safe(s["dropout_risk_level"] or "Not assessed"),
                    prob,
                    _csv_safe(s["academic_status"] or "Not assessed"),
                    acad_pct,
                ]
            )
        _log_report(None, "institutional", "Institutional Summary Report", "csv")
        return "edupredict_institutional_report.csv", buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8"

    high = sum(1 for s in students if s["dropout_risk_level"] == "High")
    med = sum(1 for s in students if s["dropout_risk_level"] == "Medium")
    low = sum(1 for s in students if s["dropout_risk_level"] == "Low")
    acad_assessed = sum(1 for s in students if s["academic_status"] is not None)
    acad_at_risk = sum(1 for s in students if s["academic_status"] == "At Risk")
    acad_on_track = sum(1 for s in students if s["academic_status"] and s["academic_status"] != "At Risk")

    summary_rows = [
        ["Metric", "Value"],
        ["Total Registered Students", str(len(students))],
        ["Students Assessed (Latest Dropout Prediction)", str(high + med + low)],
        ["High Risk Students (>=40%)", str(high)],
        ["Medium Risk Students (20-39%)", str(med)],
        ["Low Risk Students (<20%)", str(low)],
    ]
    if acad_assessed > 0:
        summary_rows.extend(
            [
                ["Academic Assessments (Latest)", str(acad_assessed)],
                ["Academic At Risk", str(acad_at_risk)],
                ["Academic On Track", str(acad_on_track)],
            ]
        )

    roster_rows = [["Student ID", "Name", "Department", "Sem", "Dropout Risk", "Dropout %", "Academic Status"]]
    for s in students[:60]:
        acad_label = "—"
        if s["academic_status"] is not None:
            acad_pct = f" ({s['academic_score'] * 100:.1f}%)" if s["academic_score"] is not None else ""
            acad_label = f"{s['academic_status']}{acad_pct}"
        roster_rows.append(
            [
                str(s["student_id"]),
                str(s["student_name"]),
                str(s["department"] or "—"),
                str(s["semester"] or "—"),
                str(s["dropout_risk_level"] or "Not assessed"),
                f"{s['dropout_risk_score'] * 100:.1f}%" if s["dropout_risk_score"] is not None else "—",
                acad_label,
            ]
        )

    pdf = _build_table_pdf(
        title="EduPredict — Institutional Summary Report",
        subtitle="Cohort risk breakdown and student coverage summary",
        sections=[
            ("Institutional Summary", summary_rows, [260, 210]),
            ("Student Roster & Latest Risk", roster_rows, [65, 100, 82, 28, 60, 48, 87]),
        ],
        notes=[
            "Model version: sem1-logistic-regression (trained on UCI Dataset 697).",
            "Dropout risk counts strictly use each student's latest saved dropout prediction (separate from academic predictions).",
        ],
    )
    _log_report(None, "institutional", "Institutional Summary Report", "pdf")
    return "edupredict_institutional_report.pdf", pdf, "application/pdf"


def generate_model_performance_report(fmt: str = "pdf") -> tuple[str, bytes, str]:
    meta = load_metadata()
    rows = meta.get("model_comparison", [])
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Feature Set", "Model", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC"])
        for r in rows:
            w.writerow([r["feature_set"], r["model"], r["accuracy"], r["precision"], r["recall"], r["f1"], r["roc_auc"]])
        _log_report(None, "model", "Model Performance Evaluation Report", "csv")
        return "edupredict_model_performance.csv", buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8"

    table_rows = [["Feature Set", "Model", "Acc", "Prec", "Recall", "F1", "AUC"]]
    for r in rows:
        table_rows.append(
            [r["feature_set"], r["model"], str(r["accuracy"]), str(r["precision"]), str(r["recall"]), str(r["f1"]), str(r["roc_auc"])]
        )
    pdf = _build_table_pdf(
        title="EduPredict — Model Performance Report",
        subtitle=f"Primary model: {meta.get('model_name')} ({meta.get('feature_set')})",
        sections=[("Held-Out Test Model Comparison (n = 885)", table_rows, [70, 145, 48, 48, 52, 48, 55])],
        notes=[
            "Evaluated on stratified 20% held-out test set (random_state=42).",
            "Logistic Regression on sem1 achieved 0.912 ROC-AUC and 85.2% recall at the 0.40 alert threshold.",
        ],
    )
    _log_report(None, "model", "Model Performance Evaluation Report", "pdf")
    return "edupredict_model_performance.pdf", pdf, "application/pdf"


def generate_dropout_risk_report(fmt: str = "pdf") -> tuple[str, bytes, str]:
    with get_connection() as connection:
        preds = connection.execute(
            """
            SELECT p.id, s.student_id AS student_code, s.student_name, s.department,
                   p.risk_score, p.risk_level, p.model_version, p.created_at
            FROM predictions p
            JOIN students s ON s.id = p.student_id
            WHERE COALESCE(p.prediction_type, 'dropout') = 'dropout'
            ORDER BY p.risk_score DESC, p.id DESC
            """
        ).fetchall()

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Prediction ID", "Student ID", "Student Name", "Department", "Risk Score %", "Risk Level", "Model Version", "Timestamp"])
        for p in preds:
            w.writerow([p["id"], _csv_safe(p["student_code"]), _csv_safe(p["student_name"]), _csv_safe(p["department"]), f"{p['risk_score']*100:.2f}%", _csv_safe(p["risk_level"]), _csv_safe(p["model_version"]), _csv_safe(p["created_at"])])
        _log_report(None, "dropout", "Dropout Risk Report", "csv")
        return "edupredict_dropout_risk_report.csv", buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8"

    rows = [["Student ID", "Student Name", "Probability", "Risk Level", "Model", "Date"]]
    for p in preds[:60]:
        rows.append([str(p["student_code"]), str(p["student_name"]), f"{p['risk_score']*100:.2f}%", str(p["risk_level"]), str(p["model_version"]), str(p["created_at"])[:16]])
    pdf = _build_table_pdf(
        title="EduPredict — Dropout Risk Assessment Report",
        subtitle="All saved dropout prediction assessments ordered by score",
        sections=[("Prediction Records", rows, [75, 115, 65, 60, 85, 70])],
        notes=["Probabilities produced by Logistic Regression with balanced class weights; treat as screening signal."],
    )
    _log_report(None, "dropout", "Dropout Risk Report", "pdf")
    return "edupredict_dropout_risk_report.pdf", pdf, "application/pdf"


def generate_dataset_analysis_report(fmt: str = "pdf") -> tuple[str, bytes, str]:
    with get_connection() as connection:
        ds_rows = connection.execute(
            "SELECT id, name, source, target_column, dataset_version, row_count, column_count, associated_model FROM datasets ORDER BY id"
        ).fetchall()

    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["ID", "Name", "Source", "Target", "Version", "Rows", "Columns", "Associated Model"])
        for d in ds_rows:
            w.writerow([d["id"], _csv_safe(d["name"]), _csv_safe(d["source"]), _csv_safe(d["target_column"]), _csv_safe(d["dataset_version"]), d["row_count"], d["column_count"], _csv_safe(d["associated_model"])])
        _log_report(None, "dataset", "Dataset Analysis Report", "csv")
        return "edupredict_dataset_report.csv", buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8"

    rows = [["Dataset Name", "Source", "Target", "Rows", "Cols", "Model"]]
    for d in ds_rows:
        rows.append([str(d["name"]), str(d["source"]), str(d["target_column"] or "—"), str(d["row_count"]), str(d["column_count"]), str(d["associated_model"] or "—")])
    pdf = _build_table_pdf(
        title="EduPredict — Dataset Registry & Analysis Report",
        subtitle="Registered benchmark and uploaded tabular datasets",
        sections=[("Registered Datasets", rows, [145, 55, 55, 50, 40, 125])],
        notes=["Incompatible schemas (UCI 697 Dropout vs UCI Student Performance G3) are strictly isolated."],
    )
    _log_report(None, "dataset", "Dataset Analysis Report", "pdf")
    return "edupredict_dataset_report.pdf", pdf, "application/pdf"


def list_generated_reports() -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT r.id, r.student_id, s.student_name, s.student_id AS student_code,
                   r.report_type, r.title, r.format, r.created_at
            FROM reports r
            LEFT JOIN students s ON s.id = r.student_id
            ORDER BY r.id DESC
            LIMIT 50
            """
        ).fetchall()
    return [dict(r) for r in rows]
