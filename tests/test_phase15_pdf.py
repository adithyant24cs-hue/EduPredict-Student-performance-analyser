"""
Phase 15 - PDF reader tests, using FAKE PDFs built by tests/pdf_samples.py.

Run from the EduPredict folder:   python tests/test_phase15_pdf.py

Needs PyMuPDF (pip install pymupdf). If it is missing, the tests SKIP instead of failing.
The scanned-PDF test also needs the Tesseract program; without it, the test checks that the app
says clearly that OCR is unavailable.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd

import pdf_samples as samples

passed, failed, skipped = 0, 0, 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def skip(name, reason):
    global skipped
    skipped += 1
    print(f"SKIP  {name}   {reason}")


def rows(result):
    """Subjects of a result as {subject: (semester, obtained, max)} for easy checking."""
    return {r["Subject"]: (r["Semester"], r["Marks Obtained"], r["Max Marks"])
            for _, r in result.subjects.iterrows()}


# ------------------------------------------------------------------ good PDFs
def good_pdf_tests(pdfx):
    print("\n[A] Reading different PDF formats")
    r = pdfx.extract_from_pdf(samples.ruled_table_pdf(), "ruled.pdf", use_ocr=False)
    check("A1 ruled table: reads without errors", r.ok and not r.errors, str(r.errors))
    got = rows(r)
    check("A1 ruled table: all 5 subjects with marks",
          len(got) == 5 and got.get("Engineering Physics", (0, 0, 0))[1:] == (35.0, 100.0), str(got))
    check("A1 ruled table: details found",
          r.info["student_name"] == "Asha Rao" and r.info["student_id"] == "1AB21CS001"
          and r.info["semester"] == 1 and r.info["sgpa"] == 6.8 and r.info["attendance"] == 82.0, str(r.info))
    check("A1 ruled table: missing fields are None, not invented",
          r.info["cgpa"] is None and r.info["backlogs"] is None)

    r = pdfx.extract_from_pdf(samples.multi_semester_pdf(), "multi.pdf", use_ocr=False)
    got = rows(r)
    check("A2 two semesters: 6 subjects", len(got) == 6, str(got))
    check("A2 two semesters: each row has the right semester",
          [got.get(s, (None,))[0] for s in ("Mathematics I", "Chemistry")] == [1.0, 1.0]
          and [got.get(s, (None,))[0] for s in ("Mathematics II", "Electronics")] == [2.0, 2.0], str(got))
    check("A2 two semesters: user is warned and per-semester SGPAs are read",
          any("Several semesters" in w for w in r.warnings) and len(r.semester_gpas) == 2 and r.info["semester"] is None)

    r = pdfx.extract_from_pdf(samples.text_lines_pdf(), "lines.pdf", use_ocr=False)
    check("A3 no table (plain lines): 4 subjects, marked 'verify'",
          len(r.subjects) == 4 and r.subjects["Check"].str.contains("verify").all(), str(rows(r)))

    r = pdfx.extract_from_pdf(samples.internal_external_pdf(), "ie.pdf", use_ocr=False)
    got = rows(r)
    check("A4 internal + external: total is calculated and flagged",
          got.get("Mathematics", (0, 0, 0))[1] == 75.0 and r.subjects["Check"].str.contains("calculated").all(), str(got))

    r = pdfx.extract_from_pdf(samples.missing_max_pdf(), "nomax.pdf", use_ocr=False)
    check("A5 no Max Marks column: max stays empty (not assumed to be 100)",
          r.subjects["Max Marks"].isna().all() and any("Maximum marks were not found" in w for w in r.warnings))

    r = pdfx.extract_from_pdf(samples.absent_pdf(), "absent.pdf", use_ocr=False)
    physics = r.subjects[r.subjects["Subject"] == "Physics"].iloc[0]
    check("A6 absent (AB): marks left empty with a note",
          pd.isna(physics["Marks Obtained"]) and "absent" in physics["Check"].lower(), str(physics.to_dict()))


# ------------------------------------------------------------------ rejected files
def rejection_tests(pdfx):
    print("\n[B] Invalid, empty and unsuitable files (the app must explain, never crash)")

    def errors_of(data, name="f.pdf", **kw):
        r = pdfx.extract_from_pdf(data, name, **kw)
        return r, " | ".join(r.errors)

    r, text = errors_of(samples.empty_file())
    check("B1 zero-byte file", not r.ok and "empty" in text.lower(), text)
    r, text = errors_of(samples.not_a_pdf())
    check("B2 text file renamed to .pdf", not r.ok and "real PDF" in text, text)
    r, text = errors_of(samples.corrupt_pdf())
    check("B3 corrupt PDF", not r.ok and len(r.errors) >= 1, text)
    r, text = errors_of(samples.password_pdf())
    check("B4 password-protected PDF", not r.ok and "password" in text.lower(), text)
    r, text = errors_of(samples.many_pages_pdf(41))
    check("B5 too many pages (41 > 40)", not r.ok and "41 pages" in text, text)
    r, text = errors_of(samples.oversized_pdf())
    check("B6 file over 10 MB", not r.ok and "MB" in text, text)
    r, text = errors_of(samples.blank_pdf(), use_ocr=False)
    check("B7 blank PDF (no OCR)", not r.ok and "No readable text" in text, text)
    r, text = errors_of(samples.blank_pdf())
    check("B8 blank PDF (OCR on) is still reported, not crashed", not r.ok and len(r.errors) >= 1, text)

    everything = {name: builder() for name, (builder, _) in samples.SAMPLES.items()}
    crashed = []
    for name, data in everything.items():
        for use_ocr in (False, True):
            try:
                pdfx.extract_from_pdf(data, name + ".pdf", use_ocr=use_ocr)
            except Exception as exc:              # the reader promises never to raise
                crashed.append(f"{name}/ocr={use_ocr}: {type(exc).__name__}")
    check("B9 no sample file makes the reader raise an exception", not crashed, str(crashed))


# ------------------------------------------------------------------ scanned PDF
def scanned_tests(pdfx):
    print("\n[C] Scanned PDF (image only)")
    data = samples.scanned_pdf()
    r = pdfx.extract_from_pdf(data, "scan.pdf", use_ocr=False)
    check("C1 scanned PDF with OCR off: clear message, no guessing",
          not r.ok and "No readable text" in " ".join(r.errors), str(r.errors))
    if pdfx.ocr_available():
        r = pdfx.extract_from_pdf(data, "scan.pdf", use_ocr=True)
        names = {s.lower() for s in r.subjects["Subject"]}
        check("C2 scanned PDF with OCR: read by OCR and user warned to check digits",
              r.ok and r.method == "ocr" and any("OCR" in w for w in r.warnings), str((r.ok, r.method, r.errors)))
        check("C3 scanned PDF with OCR: finds at least 3 of the 4 subjects",
              len(names & {"mathematics", "physics", "chemistry", "english"}) >= 3, str(names))
    else:
        r = pdfx.extract_from_pdf(data, "scan.pdf", use_ocr=True)
        check("C2 scanned PDF without Tesseract: says OCR is unavailable",
              not r.ok and "OCR" in " ".join(r.errors), str(r.errors))
        skip("C3 OCR accuracy", "Tesseract is not installed on this computer")


# ------------------------------------------------------------------ correcting extracted data
def correction_tests(pdfx):
    import performance_analyzer as analyzer
    import utils

    print("\n[D] Manual correction and the checks that follow")
    r = pdfx.extract_from_pdf(samples.ruled_table_pdf(), "ruled.pdf", use_ocr=False)
    table = r.subjects.copy()
    table.loc[0, "Marks Obtained"] = 150
    issues = pdfx.validate_extraction(r.info, table)
    check("D1 marks above the maximum are an error", any(i["level"] == "error" and "higher than maximum" in i["message"] for i in issues))
    table.loc[0, "Marks Obtained"] = 60
    check("D2 after correcting, there are no errors",
          not [i for i in pdfx.validate_extraction(r.info, table) if i["level"] == "error"])
    table.loc[0, "Max Marks"] = None
    check("D3 a missing maximum is a warning (percentage impossible), not a crash",
          any(i["level"] == "warning" and "Maximum marks are missing" in i["message"]
              for i in pdfx.validate_extraction(r.info, table)))
    bad_info = dict(r.info, attendance=140, cgpa=11)
    msgs = " ".join(i["message"] for i in pdfx.validate_extraction(bad_info, r.subjects))
    check("D4 impossible attendance / CGPA are caught", "Attendance" in msgs and "CGPA" in msgs, msgs)

    blank_row = pd.DataFrame([{c: None for c in pdfx.SUBJECT_COLUMNS}])
    padded = pd.concat([pdfx.clean_subjects_df(r.subjects), pdfx.clean_subjects_df(blank_row)], ignore_index=True)
    check("D5 an accidental blank row is removed", len(utils.drop_blank_rows(padded)) == 5)

    multi = pdfx.extract_from_pdf(samples.multi_semester_pdf(), "multi.pdf", use_ocr=False)
    analysis = analyzer.analyze_performance(utils.drop_blank_rows(multi.subjects))
    check("D6 extracted two-semester PDF -> analysis finds a declining trend",
          analysis["ok"] and analysis["trend"] == "declining", str(analysis.get("trend")))


def main():
    working = False
    for module_name in ("pymupdf", "fitz"):
        try:
            module = __import__(module_name)
            working = working or hasattr(module, "open")
        except ImportError:
            pass
    if not working:
        print("SKIP  all PDF tests: PyMuPDF is not installed (run: pip install pymupdf)")
        return 0
    import pdf_extractor as pdfx

    good_pdf_tests(pdfx)
    rejection_tests(pdfx)
    scanned_tests(pdfx)
    correction_tests(pdfx)
    print(f"\n{passed} passed, {failed} failed, {skipped} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())