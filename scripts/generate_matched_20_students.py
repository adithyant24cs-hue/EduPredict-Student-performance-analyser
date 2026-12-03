"""
Generate matching PDFs and Excel (.xlsx) workbooks across all 3 EduPredict modules
(PDF Intelligence, Dropout Prediction, Academic Prediction) for the exact 20 students
defined in demo_files/05_dropout_prediction_20_students_cohort.pdf (same Names, USNs,
and Departments).

Output folder: demo_files/20_students_matched/
"""
from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.pdf_extractor import extract_multi_student_pdf  # noqa: E402

OUT_DIR = ROOT / "demo_files" / "20_students_matched"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SUBJECTS_BY_DEPT = {
    "B.E. Computer Science": [
        ("CS101", "Engineering Mathematics I"),
        ("CS102", "Programming in C"),
        ("CS103", "Digital Logic Design"),
        ("CS104", "Computer Organization"),
        ("CS105", "Technical Communication"),
    ],
    "B.E. Electronics & Comm.": [
        ("EC101", "Engineering Mathematics I"),
        ("EC102", "Network Analysis"),
        ("EC103", "Analog Electronics"),
        ("EC104", "Signals and Systems"),
        ("EC105", "Technical Communication"),
    ],
    "B.E. Information Science": [
        ("IS101", "Engineering Mathematics I"),
        ("IS102", "Problem Solving in Python"),
        ("IS103", "Discrete Structures"),
        ("IS104", "Operating Systems Basics"),
        ("IS105", "Technical Communication"),
    ],
    "B.E. Mechanical Engg.": [
        ("ME101", "Engineering Mathematics I"),
        ("ME102", "Engineering Mechanics"),
        ("ME103", "Thermodynamics"),
        ("ME104", "Manufacturing Processes"),
        ("ME105", "Technical Communication"),
    ],
}

STYLES = getSampleStyleSheet()
GRID = TableStyle([
    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")),
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 9),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING", (0, 0), (-1, -1), 5),
])


def _grade_and_result(marks: int, max_marks: int = 100) -> tuple[str, str]:
    pct = (marks / max_marks) * 100.0
    if pct >= 90:
        return "O", "Pass"
    if pct >= 80:
        return "A+", "Pass"
    if pct >= 70:
        return "A", "Pass"
    if pct >= 60:
        return "B+", "Pass"
    if pct >= 50:
        return "B", "Pass"
    if pct >= 40:
        return "C", "Pass"
    return "F", "Fail"


def _style_header_row(ws) -> None:
    fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font


def _extract_20_students_from_pdf() -> list[dict]:
    src_pdf = ROOT / "demo_files" / "05_dropout_prediction_20_students_cohort.pdf"
    parsed = extract_multi_student_pdf(src_pdf.read_bytes(), filename=src_pdf.name)
    assert parsed["ok"] and len(parsed["students"]) == 20, "Expected 20 students in source PDF."

    meta = json.loads((ROOT / "models" / "model_metadata.json").read_text(encoding="utf-8"))
    req_features: list[str] = meta["features"]

    students = []
    for s in parsed["students"]:
        kv = s["key_values"]
        students.append({
            "student_id": kv["USN"],
            "student_name": kv["Student Name"],
            "department": kv["Department"],
            "semester": int(float(kv.get("Semester", 1))),
            "features": {
                f: (float(kv[f]) if "." in str(kv[f]) or "grade" in f else int(float(kv[f])))
                for f in req_features
            },
        })
    return students


def main() -> None:
    students = _extract_20_students_from_pdf()
    rng = random.Random(2026)

    # Copy canonical 20-student dropout PDF into matched folder
    shutil.copy2(
        ROOT / "demo_files" / "05_dropout_prediction_20_students_cohort.pdf",
        OUT_DIR / "20_students_dropout_prediction.pdf",
    )

    # ------------------------------------------------------------------
    # 1. Build Marksheet data aligned with each student's Sem-1 profile
    # ------------------------------------------------------------------
    marksheet_rows: list[list] = []
    story_pdf_intel: list = []

    for idx, stu in enumerate(students):
        dept = stu["department"]
        subj_list = SUBJECTS_BY_DEPT.get(dept, SUBJECTS_BY_DEPT["B.E. Computer Science"])
        sem1_grade_20 = float(stu["features"]["Curricular units 1st sem (grade)"])
        sem1_approved = int(stu["features"]["Curricular units 1st sem (approved)"])

        # Derive realistic subject marks matching student's actual dropout/performance standing
        if sem1_grade_20 <= 0.1 or sem1_approved == 0:
            base_pct = 33 + rng.randint(0, 8)
            attendance = rng.randint(54, 70)
        else:
            # UCI grade is on 0-20 scale (convert ~x5 onto 0-100 scale)
            base_pct = max(42, min(92, int(round(sem1_grade_20 * 5.2))))
            attendance = rng.randint(76, 95) if sem1_approved >= 5 else rng.randint(68, 82)

        # Page in PDF Intelligence marksheet PDF
        story_pdf_intel.append(Paragraph("Sunrise Institute of Technology — Semester 1 Marksheet", STYLES["Title"]))
        story_pdf_intel.append(Paragraph(f"Verified Student Record ({idx + 1}/20)", STYLES["Heading3"]))
        story_pdf_intel.append(Paragraph(f"Student Name: {stu['student_name']}", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph(f"USN: {stu['student_id']}", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph(f"Course: {dept}", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph(f"Semester: {stu['semester']}", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph("Academic Year: 2024-25", STYLES["Normal"]))
        story_pdf_intel.append(Spacer(1, 10))

        pdf_table = [["Subject Code", "Subject", "Marks Obtained", "Max Marks", "Grade", "Result"]]
        sub_marks = []
        backlogs = 0
        for s_idx, (code, subj) in enumerate(subj_list):
            if sem1_approved == 0 and s_idx < 3:
                m = max(14, min(38, base_pct + rng.randint(-6, 5)))
            else:
                m = max(18, min(98, base_pct + rng.randint(-10, 10)))
            g, res = _grade_and_result(m, 100)
            if res == "Fail":
                backlogs += 1
            sub_marks.append((code, subj, m, g, res))
            pdf_table.append([code, subj, str(m), "100", g, res])

        overall_pct = round(sum(x[2] for x in sub_marks) / len(sub_marks), 1)
        sgpa = round(min(9.9, max(2.2, overall_pct / 10.0 + 0.3)), 2)

        for code, subj, m, g, res in sub_marks:
            marksheet_rows.append([
                stu["student_id"],
                stu["student_name"],
                dept,
                stu["semester"],
                code,
                subj,
                m,
                100,
                g,
                res,
                attendance,
                sgpa,
                backlogs,
            ])

        tbl = Table(pdf_table, colWidths=[70, 175, 80, 65, 45, 50])
        tbl.setStyle(GRID)
        story_pdf_intel.append(tbl)
        story_pdf_intel.append(Spacer(1, 10))
        story_pdf_intel.append(Paragraph(f"Overall Percentage: {overall_pct}%", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph(f"SGPA: {sgpa}", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph(f"Attendance: {attendance}%", STYLES["Normal"]))
        story_pdf_intel.append(Paragraph(f"Backlogs: {backlogs}", STYLES["Normal"]))
        if idx < len(students) - 1:
            story_pdf_intel.append(PageBreak())

    SimpleDocTemplate(str(OUT_DIR / "20_students_pdf_intelligence_marksheets.pdf"), pagesize=A4).build(story_pdf_intel)
    shutil.copy2(
        OUT_DIR / "20_students_pdf_intelligence_marksheets.pdf",
        OUT_DIR / "20_students_academic_marksheets.pdf",
    )

    # Save PDF Intelligence / Academic Marksheets Excel (.xlsx)
    ms_headers = [
        "student_id", "student_name", "course", "semester", "code", "subject",
        "marks_obtained", "max_marks", "grade", "result", "attendance", "sgpa", "backlogs",
    ]
    wb_ms = openpyxl.Workbook()
    ws_ms = wb_ms.active
    ws_ms.title = "Marksheets_20_Students"
    ws_ms.append(ms_headers)
    for r in marksheet_rows:
        ws_ms.append(r)
    _style_header_row(ws_ms)
    wb_ms.save(OUT_DIR / "20_students_pdf_intelligence_marksheets.xlsx")

    # ------------------------------------------------------------------
    # 2. Save exact 20-Student Dropout Prediction Excel (.xlsx)
    # ------------------------------------------------------------------
    dropout_features = list(students[0]["features"].keys())
    drop_headers = ["student_id", "student_name", "department", "semester", *dropout_features]
    wb_drop = openpyxl.Workbook()
    ws_drop = wb_drop.active
    ws_drop.title = "Dropout_20_Students"
    ws_drop.append(drop_headers)
    drop_rows = []
    for stu in students:
        row = [stu["student_id"], stu["student_name"], stu["department"], stu["semester"], *[stu["features"][f] for f in dropout_features]]
        drop_rows.append(row)
        ws_drop.append(row)
    _style_header_row(ws_drop)
    wb_drop.save(OUT_DIR / "20_students_dropout_prediction.xlsx")

    # ------------------------------------------------------------------
    # 3. Academic UCI Mid-Term (PDF + Excel) & Early (Excel) for same 20 students
    # ------------------------------------------------------------------
    acad_meta = json.loads((ROOT / "models" / "academic_performance_metadata.json").read_text(encoding="utf-8"))
    early_features: list[str] = acad_meta["tracks"]["math"]["feature_sets"]["early"]["features"]
    midterm_features: list[str] = acad_meta["tracks"]["math"]["feature_sets"]["midterm"]["features"]
    df_math = pd.read_csv(ROOT / "data" / "processed" / "student_math_clean.csv")

    # Pick math rows matching each student's Sem-1 performance tier so G1/G2 correlate coherently
    high_g = df_math[df_math["G3"] >= 14].reset_index(drop=True)
    mid_g = df_math[df_math["G3"].between(10, 13)].reset_index(drop=True)
    low_g = df_math[df_math["G3"] < 10].reset_index(drop=True)

    acad_early_rows: list[list] = []
    acad_mid_rows: list[list] = []

    buf = canvas.Canvas(str(OUT_DIR / "20_students_academic_uci_midterm.pdf"), pagesize=A4)
    for idx, stu in enumerate(students):
        sem1_approved = int(stu["features"]["Curricular units 1st sem (approved)"])
        if sem1_approved == 0:
            src = low_g.iloc[idx % len(low_g)]
        elif sem1_approved >= 5:
            src = high_g.iloc[idx % len(high_g)]
        else:
            src = mid_g.iloc[idx % len(mid_g)]

        acad_early_rows.append([
            stu["student_id"], stu["student_name"], stu["department"], stu["semester"],
            *[src[f] for f in early_features],
        ])
        acad_mid_rows.append([
            stu["student_id"], stu["student_name"], stu["department"], stu["semester"],
            *[src[f] for f in midterm_features],
        ])

        y = 805
        buf.setFont("Helvetica-Bold", 12)
        buf.drawString(45, y, "EduPredict — Academic Performance UCI Profile (Mid-Term)")
        y -= 20
        buf.setFont("Helvetica", 9.0)
        for line in (
            f"Student Name: {stu['student_name']}",
            f"USN: {stu['student_id']}",
            f"Department: {stu['department']}",
            f"Semester: {stu['semester']}",
        ):
            buf.drawString(45, y, line)
            y -= 14
        y -= 4
        for feat in midterm_features:
            buf.drawString(45, y, f"{feat}: {src[feat]}")
            y -= 17
        if idx < len(students) - 1:
            buf.showPage()
    buf.save()

    wb_ae = openpyxl.Workbook()
    ws_ae = wb_ae.active
    ws_ae.title = "Academic_Early_20"
    ws_ae.append(["student_id", "student_name", "department", "semester", *early_features])
    for r in acad_early_rows:
        ws_ae.append(r)
    _style_header_row(ws_ae)
    wb_ae.save(OUT_DIR / "20_students_academic_uci_early.xlsx")

    wb_am = openpyxl.Workbook()
    ws_am = wb_am.active
    ws_am.title = "Academic_Midterm_20"
    ws_am.append(["student_id", "student_name", "department", "semester", *midterm_features])
    for r in acad_mid_rows:
        ws_am.append(r)
    _style_header_row(ws_am)
    wb_am.save(OUT_DIR / "20_students_academic_uci_midterm.xlsx")

    # ------------------------------------------------------------------
    # 4. Combined Multi-Sheet Master Excel Reference Workbook
    # ------------------------------------------------------------------
    wb_all = openpyxl.Workbook()
    ws_roster = wb_all.active
    ws_roster.title = "1_Student_Roster"
    ws_roster.append(["student_id", "student_name", "department", "semester"])
    for stu in students:
        ws_roster.append([stu["student_id"], stu["student_name"], stu["department"], stu["semester"]])
    _style_header_row(ws_roster)

    ws2 = wb_all.create_sheet("2_PDF_Marksheets_100Rows")
    ws2.append(ms_headers)
    for r in marksheet_rows:
        ws2.append(r)
    _style_header_row(ws2)

    ws3 = wb_all.create_sheet("3_Dropout_20_Features")
    ws3.append(drop_headers)
    for r in drop_rows:
        ws3.append(r)
    _style_header_row(ws3)

    ws4 = wb_all.create_sheet("4_Academic_Midterm_32Feat")
    ws4.append(["student_id", "student_name", "department", "semester", *midterm_features])
    for r in acad_mid_rows:
        ws4.append(r)
    _style_header_row(ws4)
    wb_all.save(OUT_DIR / "20_students_combined_all_modules.xlsx")

    print(f"Created matched 20-student files in {OUT_DIR}:")
    for p in sorted(OUT_DIR.iterdir()):
        print(f"  {p.name:<50} {p.stat().st_size / 1024:>7.1f} KB")


if __name__ == "__main__":
    main()
