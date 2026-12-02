"""
Generate realistic large multi-student demo files (PDF, Excel, CSV) for EduPredict
guide & panel demonstrations across:
  1. PDF Intelligence
  2. Dropout Prediction
  3. Academic Prediction

All student names, IDs, and marksheets are invented / synthetic.
Outputs are saved to: C:\\Users\\adith\\EduPredict\\demo_files\\
"""
from __future__ import annotations

import csv
import io
import json
import random
import sys
from pathlib import Path

import openpyxl
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "demo_files"
OUT_DIR.mkdir(parents=True, exist_ok=True)

FIRST_NAMES = [
    "Aarav", "Asha", "Vikram", "Meera", "Karthik", "Ananya", "Rohan", "Divya",
    "Siddharth", "Neha", "Aditya", "Priya", "Nikhil", "Sneha", "Rahul", "Kavya",
    "Arjun", "Pooja", "Varun", "Shreya", "Harsha", "Nandini", "Pranav", "Tanvi",
    "Kiran", "Riya", "Surya", "Lakshmi", "Tejas", "Swathi",
]
LAST_NAMES = [
    "Rao", "Menon", "Nair", "Iyer", "Sharma", "Deshmukh", "Kulkarni", "Reddy",
    "Patel", "Joshi", "Verma", "Bhat", "Hegde", "Shetty", "Gupta", "Das",
    "Pillai", "Kamble", "Agarwal", "Chatterjee",
]
COURSES = [
    ("B.E. Computer Science", "CS"),
    ("B.E. Electronics & Comm.", "EC"),
    ("B.E. Information Science", "IS"),
    ("B.E. Mechanical Engg.", "ME"),
]
SUBJECT_CATALOG = {
    1: [
        ("MA101", "Engineering Mathematics I"),
        ("PH101", "Engineering Physics"),
        ("CS101", "Programming in C"),
        ("EE101", "Basic Electrical Engineering"),
        ("HS101", "Technical Communication"),
    ],
    2: [
        ("MA201", "Engineering Mathematics II"),
        ("CH201", "Engineering Chemistry"),
        ("CS201", "Data Structures"),
        ("EC201", "Digital Electronics"),
        ("HS201", "Environmental Studies"),
    ],
    3: [
        ("CS301", "Design & Analysis of Algorithms"),
        ("CS302", "Computer Organization"),
        ("CS303", "Database Management Systems"),
        ("MA301", "Discrete Mathematics"),
        ("CS304", "Object Oriented Programming"),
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


def _student_name(idx: int) -> str:
    return f"{FIRST_NAMES[idx % len(FIRST_NAMES)]} {LAST_NAMES[(idx * 7 + idx // 5) % len(LAST_NAMES)]}"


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


def _build_marksheet_story(
    student_count: int,
    include_issues: bool = False,
    seed: int = 42,
) -> list:
    rng = random.Random(seed)
    story: list = []

    for i in range(student_count):
        course_name, dept_code = COURSES[i % len(COURSES)]
        sem = (i % 3) + 1
        usn = f"1SI23{dept_code}{i + 1:03d}"
        name = _student_name(i)

        # Tiered profile: toppers, average, struggling/at-risk
        profile = i % 5
        if profile == 0:
            base, att = 84, rng.randint(86, 97)
        elif profile in (1, 2):
            base, att = 67, rng.randint(76, 89)
        elif profile == 3:
            base, att = 53, rng.randint(68, 79)
        else:
            base, att = 38, rng.randint(52, 72)

        if include_issues and i == 4:
            # Duplicate USN of student 0
            usn = f"1SI23{COURSES[0][1]}001"
            name = _student_name(0)
        elif include_issues and i == 5:
            # Missing student name -> triggers Needs Review warning
            name = ""

        story.append(Paragraph("Sunrise Institute of Technology — Semester Marksheet", STYLES["Title"]))
        story.append(Paragraph(f"Academic Cohort Report (Demo Record {i + 1}/{student_count})", STYLES["Heading3"]))
        if name:
            story.append(Paragraph(f"Student Name: {name}", STYLES["Normal"]))
        story.append(Paragraph(f"USN: {usn}", STYLES["Normal"]))
        story.append(Paragraph(f"Course: {course_name}", STYLES["Normal"]))
        story.append(Paragraph(f"Semester: {sem}", STYLES["Normal"]))
        story.append(Paragraph("Academic Year: 2024-25", STYLES["Normal"]))
        story.append(Spacer(1, 10))

        rows = [["Subject Code", "Subject", "Marks Obtained", "Max Marks", "Grade", "Result"]]
        total = 0
        backlogs = 0
        for code, subj in SUBJECT_CATALOG[sem]:
            m = max(12, min(99, base + rng.randint(-14, 14)))
            g, res = _grade_and_result(m, 100)
            if res == "Fail":
                backlogs += 1
            total += m
            rows.append([code, subj, str(m), "100", g, res])

        tbl = Table(rows, colWidths=[70, 175, 80, 65, 45, 50])
        tbl.setStyle(GRID)
        story.append(tbl)
        story.append(Spacer(1, 10))

        pct = round(total / 5.0, 1)
        sgpa = round(min(9.9, max(2.5, pct / 10.0 + 0.4)), 2)
        story.append(Paragraph(f"Overall Percentage: {pct}%", STYLES["Normal"]))
        story.append(Paragraph(f"SGPA: {sgpa}", STYLES["Normal"]))
        story.append(Paragraph(f"Attendance: {att}%", STYLES["Normal"]))
        story.append(Paragraph(f"Backlogs: {backlogs}", STYLES["Normal"]))

        if i < student_count - 1:
            story.append(PageBreak())

    return story


def generate_pdf_intelligence_demos() -> None:
    # 1. Clean 25-student multi-page PDF
    doc1 = SimpleDocTemplate(str(OUT_DIR / "01_pdf_intelligence_25_students_marksheets.pdf"), pagesize=A4)
    doc1.build(_build_marksheet_story(25, include_issues=False, seed=101))

    # 2. 6-student PDF with duplicate + missing name
    doc2 = SimpleDocTemplate(str(OUT_DIR / "02_pdf_intelligence_validation_and_duplicates.pdf"), pagesize=A4)
    doc2.build(_build_marksheet_story(6, include_issues=True, seed=202))

    # 3 & 4. Large Excel (150 students = 750 rows) & CSV (300 students = 1,500 rows)
    def _tabular_marksheet_rows(n_students: int, seed: int) -> list[list]:
        rng = random.Random(seed)
        rows = [["student_id", "student_name", "course", "semester", "code", "subject", "marks_obtained", "max_marks", "grade", "result", "attendance", "sgpa", "backlogs"]]
        for i in range(n_students):
            course_name, dept_code = COURSES[i % len(COURSES)]
            sem = (i % 3) + 1
            usn = f"1SI24{dept_code}{i + 1:04d}"
            name = _student_name(i + 3)
            profile = i % 4
            base = 82 if profile == 0 else (66 if profile == 1 else (52 if profile == 2 else 37))
            att = rng.randint(58, 97) if profile == 3 else rng.randint(74, 96)
            marks_list = [max(10, min(99, base + rng.randint(-12, 12))) for _ in range(5)]
            sgpa = round(min(9.9, max(2.8, sum(marks_list) / 50.0 + 0.4)), 2)
            backlogs = sum(1 for m in marks_list if m < 40)
            for (code, subj), m in zip(SUBJECT_CATALOG[sem], marks_list):
                g, res = _grade_and_result(m, 100)
                rows.append([usn, name, course_name, sem, code, subj, m, 100, g, res, att, sgpa, backlogs])
        return rows

    xl_rows = _tabular_marksheet_rows(150, seed=303)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Marksheets_150_Students"
    for r in xl_rows:
        ws.append(r)
    wb.save(OUT_DIR / "03_pdf_intelligence_150_students_marksheet.xlsx")

    csv_rows = _tabular_marksheet_rows(300, seed=404)
    with (OUT_DIR / "04_pdf_intelligence_300_students_marksheet.csv").open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(csv_rows)


def generate_dropout_demos() -> None:
    meta = json.loads((ROOT / "models" / "model_metadata.json").read_text(encoding="utf-8"))
    req_features: list[str] = meta["features"]
    df_clean = pd.read_csv(ROOT / "data" / "processed" / "dropout_clean.csv")
    df_pool = df_clean[req_features].dropna().reset_index(drop=True)

    # Pick a balanced mix of high/medium/low feature rows from the processed pool
    rng = random.Random(505)
    high_pool = df_pool[df_pool["Curricular units 1st sem (approved)"] <= 1].reset_index(drop=True)
    low_pool = df_pool[(df_pool["Curricular units 1st sem (approved)"] >= 5) & (df_pool["Debtor"] == 0)].reset_index(drop=True)
    mid_pool = df_pool[(df_pool["Curricular units 1st sem (approved)"].between(2, 4))].reset_index(drop=True)

    def _pick_row(idx: int) -> dict:
        bucket = idx % 10
        if bucket in (0, 1, 2):
            src = high_pool.iloc[idx % len(high_pool)]
        elif bucket in (3, 4):
            src = mid_pool.iloc[idx % len(mid_pool)]
        else:
            src = low_pool.iloc[idx % len(low_pool)]
        return {f: (int(src[f]) if float(src[f]).is_integer() and f != "Curricular units 1st sem (grade)" and "grade" not in f else round(float(src[f]), 2)) for f in req_features}

    # 5. 20-page PDF with all 20 required features per student
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    for i in range(20):
        course_name, dept_code = COURSES[i % len(COURSES)]
        usn = f"1SI23DR{i + 1:03d}"
        name = _student_name(i + 2)
        feat_row = _pick_row(i)
        y = 790
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(50, y, "EduPredict — Student Enrollment & Sem-1 Dropout Dossier (Demo)")
        y -= 24
        pdf.setFont("Helvetica", 10)
        lines = [
            f"Student Name: {name}",
            f"USN: {usn}",
            f"Department: {course_name}",
            "Semester: 1",
            "--- Required 20 Enrollment & Semester-1 Features ---",
            *[f"{feat}: {feat_row[feat]}" for feat in req_features],
        ]
        for line in lines:
            pdf.drawString(50, y, line)
            y -= 18
        if i < 19:
            pdf.showPage()
    pdf.save()
    (OUT_DIR / "05_dropout_prediction_20_students_cohort.pdf").write_bytes(buf.getvalue())

    # 6. 1,000-student CSV (+ 3 invalid feature rows to showcase error isolation & Retry Failed)
    csv_path = OUT_DIR / "06_dropout_prediction_1000_students_large.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["student_id", "student_name", "department", "semester", *req_features])
        for i in range(1000):
            course_name, dept_code = COURSES[i % len(COURSES)]
            usn = f"1SI24DR{i + 1:04d}"
            name = _student_name(i + rng.randint(0, 5))
            row = _pick_row(i)
            if i in (14, 279, 739):
                row["Marital status"] = 999  # Deliberate invalid code for isolated error demo
            writer.writerow([usn, name, course_name, 1, *[row[f] for f in req_features]])

    # 7. 250-student clean Excel cohort
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dropout_Cohort_250"
    ws.append(["student_id", "student_name", "department", "semester", *req_features])
    for i in range(250):
        course_name, _ = COURSES[i % len(COURSES)]
        row = _pick_row(i + 50)
        ws.append([f"1SI24EX{i + 1:03d}", _student_name(i + 4), course_name, 1, *[row[f] for f in req_features]])
    wb.save(OUT_DIR / "07_dropout_prediction_250_students.xlsx")


def generate_academic_demos() -> None:
    meta = json.loads((ROOT / "models" / "academic_performance_metadata.json").read_text(encoding="utf-8"))
    early_features: list[str] = meta["tracks"]["math"]["feature_sets"]["early"]["features"]
    midterm_features: list[str] = meta["tracks"]["math"]["feature_sets"]["midterm"]["features"]

    df_math = pd.read_csv(ROOT / "data" / "processed" / "student_math_clean.csv")

    # 8. 25-student Marksheet PDF for Academic Marksheet Cohort Analysis (multi-semester)
    doc_acad = SimpleDocTemplate(str(OUT_DIR / "08_academic_marksheets_25_students.pdf"), pagesize=A4)
    doc_acad.build(_build_marksheet_story(25, include_issues=False, seed=808))

    # 9. 20-page PDF containing UCI Mid-Term 32 features for PDF -> G3 Forecasting demo
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    for i in range(20):
        src = df_math.iloc[(i * 17) % len(df_math)]
        name = _student_name(i + 6)
        usn = f"1SI24AC{i + 1:03d}"
        y = 805
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(45, y, "EduPredict — Academic Performance UCI Profile (Mid-Term Demo)")
        y -= 20
        pdf.setFont("Helvetica", 9.0)
        pdf.drawString(45, y, f"Student Name: {name}")
        y -= 14
        pdf.drawString(45, y, f"USN: {usn}")
        y -= 14
        pdf.drawString(45, y, "Department: Mathematics")
        y -= 14
        pdf.drawString(45, y, "Semester: 2")
        y -= 18
        for feat in midterm_features:
            pdf.drawString(45, y, f"{feat}: {src[feat]}")
            y -= 17
        if i < 19:
            pdf.showPage()
    pdf.save()
    (OUT_DIR / "09_academic_uci_midterm_20_students.pdf").write_bytes(buf.getvalue())

    # 10. 500-student Early Warning CSV cohort
    with (OUT_DIR / "10_academic_uci_early_500_students.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["student_id", "student_name", "department", "semester", *early_features])
        for i in range(500):
            src = df_math.iloc[i % len(df_math)]
            writer.writerow([
                f"1SI24AE{i + 1:04d}",
                _student_name(i + 1),
                "Mathematics",
                1,
                *[src[f] for f in early_features],
            ])

    # 11. 300-student Mid-Term Excel cohort (+ 2 rows with invalid absences=-5 for error demo)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Academic_Midterm_300"
    ws.append(["student_id", "student_name", "department", "semester", *midterm_features])
    for i in range(300):
        src = df_math.iloc[(i * 3) % len(df_math)]
        vals = {f: src[f] for f in midterm_features}
        if i in (9, 149):
            vals["absences"] = -5  # Deliberate invalid negative value
        ws.append([f"1SI24AM{i + 1:03d}", _student_name(i + 8), "Mathematics", 2, *[vals[f] for f in midterm_features]])
    wb.save(OUT_DIR / "11_academic_uci_midterm_300_students.xlsx")


if __name__ == "__main__":
    generate_pdf_intelligence_demos()
    generate_dropout_demos()
    generate_academic_demos()
    print(f"Generated demo files in {OUT_DIR}:")
    for p in sorted(OUT_DIR.iterdir()):
        print(f"  {p.name:<54} {p.stat().st_size / 1024:>8.1f} KB")
