"""
pdf_samples.py - builds FAKE academic PDFs for testing the PDF reader (Phase 15).

All names, IDs and marks below are invented. Never use real student documents for testing.

Two ways to use this file:
  * tests/test_phase15_pdf.py imports the builders and tests them in memory.
  * run   python tests/pdf_samples.py   to write the files into tests/sample_pdfs/ so you can
    upload them by hand in the running app.
"""
import io
import os
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

STYLES = getSampleStyleSheet()
GRID = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)])


def _build(story, **kwargs) -> bytes:
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, **kwargs).build(story)
    return buffer.getvalue()


def _lines(*texts):
    return [Paragraph(t, STYLES["Normal"]) for t in texts]


def _table(rows):
    table = Table(rows)
    table.setStyle(GRID)
    return table


# ------------------------------------------------------------------ good PDFs
def ruled_table_pdf() -> bytes:
    """The standard case: details at the top, a ruled marks table, SGPA and attendance."""
    rows = [["Subject Code", "Subject", "Marks Obtained", "Max Marks", "Result"],
            ["MA101", "Engineering Mathematics", "78", "100", "Pass"],
            ["PH101", "Engineering Physics", "35", "100", "Fail"],
            ["CS101", "Programming in C", "88", "100", "Pass"],
            ["EE101", "Basic Electrical Engineering", "52", "100", "Pass"],
            ["HS101", "Communication Skills", "71", "100", "Pass"]]
    return _build(
        [Paragraph("Sample University - Semester Marksheet (FAKE DATA)", STYLES["Title"])]
        + _lines("Student Name: Asha Rao", "USN: 1AB21CS001", "Course: B.E. Computer Science",
                 "Semester: 1", "Academic Year: 2024-25")
        + [Spacer(1, 12), _table(rows), Spacer(1, 12)] + _lines("SGPA: 6.8", "Attendance: 82%"))


def multi_semester_pdf() -> bytes:
    """Two semesters on two pages, each with its own table, plus per-semester SGPA lines."""
    def semester(number, subjects):
        rows = [["Subject", "Marks Obtained", "Max Marks"]] + [[n, str(m), "100"] for n, m in subjects]
        return (_lines("Student Name: Ravi Kumar", "USN: 1AB21CS002", f"Semester: {number}")
                + [Spacer(1, 10), _table(rows)])
    story = (semester(1, [("Mathematics I", 70), ("Physics", 64), ("Chemistry", 58)]) + [PageBreak()]
             + semester(2, [("Mathematics II", 55), ("Data Structures", 48), ("Electronics", 42)])
             + [Spacer(1, 12)] + _lines("Semester 1 SGPA: 7.2", "Semester 2 SGPA: 6.1"))
    return _build(story)


def text_lines_pdf() -> bytes:
    """No table at all: one line per subject, like 'Mathematics 82 100'."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    y = 780
    for text in ["Sample College Progress Report (FAKE DATA)", "Student Name: Meena Iyer",
                 "Semester: 2", "", "Mathematics 82 100", "Physics 58 100", "English 71 100",
                 "Programming 90 100", "", "Attendance: 91%"]:
        pdf.drawString(60, y, text)
        y -= 22
    pdf.save()
    return buffer.getvalue()


def internal_external_pdf() -> bytes:
    """Marks split into Internal and External columns; the reader should add them up."""
    rows = [["Subject", "Internal", "External", "Max Marks"],
            ["Mathematics", "20", "55", "100"], ["Physics", "15", "30", "100"],
            ["Chemistry", "18", "40", "100"]]
    return _build(_lines("Student Name: Farah Khan", "Semester: 3") + [Spacer(1, 10), _table(rows)])


# ------------------------------------------------------------------ incomplete / awkward PDFs
def missing_max_pdf() -> bytes:
    """No Max Marks column. The reader must NOT assume 100."""
    rows = [["Subject", "Marks Obtained"], ["Mathematics", "64"], ["Physics", "47"]]
    return _build(_lines("Student Name: Neel Shah", "Semester: 1") + [Spacer(1, 10), _table(rows)])


def absent_pdf() -> bytes:
    """One subject marked AB (absent): marks must stay empty, with a note."""
    rows = [["Subject", "Marks Obtained", "Max Marks"], ["Mathematics", "66", "100"],
            ["Physics", "AB", "100"], ["Chemistry", "59", "100"]]
    return _build(_lines("Student Name: Tara Das", "Semester: 1") + [Spacer(1, 10), _table(rows)])


def blank_pdf() -> bytes:
    """A valid PDF whose page contains nothing."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def scanned_pdf() -> bytes:
    """A marksheet that is only a picture (no text layer), so it needs OCR."""
    from PIL import Image, ImageDraw, ImageFont
    font = None
    try:
        import matplotlib
        font_path = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
        font = ImageFont.truetype(str(font_path), 34)
    except Exception:
        try:
            font = ImageFont.load_default(size=34)
        except Exception:
            font = ImageFont.load_default()
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    lines = ["Sample College Marksheet (FAKE DATA)", "Student Name: Kiran Bose", "Semester: 1", "",
             "Mathematics 74 100", "Physics 61 100", "Chemistry 38 100", "English 80 100", "",
             "Attendance: 77%"]
    y = 120
    for text in lines:
        draw.text((100, y), text, fill="black", font=font)
        y += 70
    image_buffer = io.BytesIO()
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)
    from reportlab.lib.utils import ImageReader
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.drawImage(ImageReader(image_buffer), 0, 0, width=A4[0], height=A4[1])
    pdf.save()
    return buffer.getvalue()


# ------------------------------------------------------------------ files that must be rejected
def password_pdf() -> bytes:
    from reportlab.lib.pdfencrypt import StandardEncryption
    return _build(_lines("Secret marksheet (FAKE DATA)"), encrypt=StandardEncryption("secret", canPrint=1))


def many_pages_pdf(pages: int = 41) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    for number in range(pages):
        pdf.drawString(60, 780, f"Page {number + 1} (FAKE DATA)")
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def oversized_pdf() -> bytes:
    """A valid PDF padded to about 11 MB (the limit is 10 MB)."""
    return ruled_table_pdf() + b"\n%" + b"0" * (11 * 1024 * 1024) + b"\n"


def not_a_pdf() -> bytes:
    return b"This is just a text file that someone renamed to .pdf"


def corrupt_pdf() -> bytes:
    return b"%PDF-1.4\n1 0 obj << /Broken true\nthis file is damaged and cannot be opened\n"


def empty_file() -> bytes:
    return b""


# name -> (builder, file name used when written to disk)
SAMPLES = {
    "ruled_table": (ruled_table_pdf, "01_ruled_table.pdf"),
    "multi_semester": (multi_semester_pdf, "02_multi_semester.pdf"),
    "text_lines": (text_lines_pdf, "03_text_lines_no_table.pdf"),
    "internal_external": (internal_external_pdf, "04_internal_external.pdf"),
    "missing_max": (missing_max_pdf, "05_missing_max_marks.pdf"),
    "absent": (absent_pdf, "06_absent_student.pdf"),
    "scanned": (scanned_pdf, "07_scanned_image_only.pdf"),
    "blank": (blank_pdf, "08_blank_page.pdf"),
    "password": (password_pdf, "09_password_protected.pdf"),
    "many_pages": (many_pages_pdf, "10_too_many_pages.pdf"),
    "not_a_pdf": (not_a_pdf, "11_text_renamed_to_pdf.pdf"),
    "corrupt": (corrupt_pdf, "12_corrupt.pdf"),
    "empty_file": (empty_file, "13_zero_bytes.pdf"),
}


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent / "sample_pdfs"
    out_dir.mkdir(exist_ok=True)
    for name, (builder, filename) in SAMPLES.items():
        (out_dir / filename).write_bytes(builder())
    (out_dir / "14_oversized_11MB.pdf").write_bytes(oversized_pdf())
    print(f"Wrote {len(SAMPLES) + 1} FAKE sample PDFs to {out_dir}")
    for path in sorted(out_dir.glob("*.pdf")):
        print(f"  {path.name:<34} {os.path.getsize(path) / 1024:>9.1f} KB")