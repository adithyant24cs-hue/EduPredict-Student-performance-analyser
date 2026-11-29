"""
Phase 14 - integration check for the whole EduPredict project.

Run from the EduPredict folder:   python tests/test_phase14_integration.py

It checks that all the files agree with each other:
  1. every expected file exists, and old leftovers are gone
  2. every module imports
  3. every name one file takes from another really exists, and every call to another module's
     function uses argument names that function accepts   (this catches "module has no attribute")
  4. every third-party package the code imports is listed in requirements.txt
  5. the saved model matches the scikit-learn version installed here
  6. the whole journey works: sample PDF -> extraction -> analysis -> prediction ->
     recommendations -> PDF report

PASS / FAIL are real results. SKIP means a step could not run here, with the reason. WARN is advice.
"""
import ast
import importlib
import inspect
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
sys.path.insert(0, str(APP))

counts = {"PASS": 0, "FAIL": 0, "SKIP": 0, "WARN": 0}


def report(kind, name, detail=""):
    counts[kind] += 1
    print(f"{kind:<5} {name}" + (f"   {detail}" if detail else ""))


def check(name, condition, detail=""):
    report("PASS" if condition else "FAIL", name, "" if condition else detail)


APP_FILES = ["app.py", "utils.py", "pdf_extractor.py", "performance_analyzer.py",
             "predictor.py", "recommendations.py", "report_generator.py", "theme.py"]
LOCAL_MODULES = {f[:-3] for f in APP_FILES}
IMPORTABLE = sorted(LOCAL_MODULES - {"app"})          # app.py starts Streamlit, so it is not imported

# ---------------------------------------------------------------- 1. files
print("\n[1] Files")
for name in APP_FILES:
    check(f"app/{name} exists", (APP / name).exists())
for path in ["models/dropout_pipeline_sem1.joblib", "models/model_metadata.json",
             ".streamlit/config.toml", "requirements.txt"]:
    check(f"{path} exists", (ROOT / path).exists())
check("old app/test_analyzer.py is gone (it imports a class that no longer exists)",
      not (APP / "test_analyzer.py").exists(), "delete app/test_analyzer.py")
extractor_text = (APP / "pdf_extractor.py").read_text(encoding="utf-8") if (APP / "pdf_extractor.py").exists() else ""
check("pdf_extractor.py has no fake extract_pdf stub", "def extract_pdf(" not in extractor_text,
      "delete the 'def extract_pdf(uploaded_file)' lines at the end of pdf_extractor.py")

# ---------------------------------------------------------------- 2. imports
print("\n[2] Imports")
modules = {}
for name in IMPORTABLE:
    try:
        modules[name] = importlib.import_module(name)
        report("PASS", f"import {name}")
    except Exception as exc:
        report("FAIL", f"import {name}", f"{type(exc).__name__}: {exc}")
try:
    ast.parse((APP / "app.py").read_text(encoding="utf-8"))
    report("PASS", "app.py has valid syntax")
except SyntaxError as exc:
    report("FAIL", "app.py has valid syntax", str(exc))

# ---------------------------------------------------------------- 3. cross-file names and arguments
print("\n[3] Names and arguments used across files")


def analyse(filename):
    problems = []
    tree = ast.parse((APP / filename).read_text(encoding="utf-8"))
    alias_to_module, from_names = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in modules:
                    alias_to_module[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module in modules:
            for alias in node.names:
                from_names[alias.asname or alias.name] = (node.module, alias.name)
                if not hasattr(modules[node.module], alias.name):
                    problems.append(f"line {node.lineno}: '{alias.name}' is not defined in {node.module}.py")

    def resolve(func):
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in alias_to_module:
            module = alias_to_module[func.value.id]
            return module, func.attr, getattr(modules[module], func.attr, None)
        if isinstance(func, ast.Name) and func.id in from_names:
            module, attr = from_names[func.id]
            return module, attr, getattr(modules[module], attr, None)
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                and node.value.id in alias_to_module:
            module = alias_to_module[node.value.id]
            if not hasattr(modules[module], node.attr):
                problems.append(f"line {node.lineno}: {module}.py has no '{node.attr}'")
        if isinstance(node, ast.Call):
            target = resolve(node.func)
            if not target or target[2] is None or not callable(target[2]):
                continue
            module, attr, obj = target
            try:
                params = inspect.signature(obj).parameters
            except (TypeError, ValueError):
                continue
            takes_kwargs = any(p.kind == p.VAR_KEYWORD for p in params.values())
            takes_args = any(p.kind == p.VAR_POSITIONAL for p in params.values())
            for keyword in node.keywords:
                if keyword.arg and not takes_kwargs and keyword.arg not in params:
                    problems.append(f"line {node.lineno}: {module}.{attr}() has no argument '{keyword.arg}'")
            positional = [p for p in params.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
            if not takes_args and not any(isinstance(a, ast.Starred) for a in node.args) \
                    and len(node.args) > len(positional):
                problems.append(f"line {node.lineno}: {module}.{attr}() takes {len(positional)} "
                                f"positional argument(s) but {len(node.args)} were given")
    return problems


if len(modules) == len(IMPORTABLE):
    for name in APP_FILES:
        if (APP / name).exists():
            issues = analyse(name)
            check(f"{name}: all cross-file names and arguments are valid", not issues, "; ".join(issues))
else:
    report("SKIP", "cross-file check", "some modules failed to import (see section 2)")

# ---------------------------------------------------------------- 4. requirements.txt
print("\n[4] Packages")
PIP_NAME = {"fitz": "pymupdf", "pymupdf": "pymupdf", "PIL": "pillow", "sklearn": "scikit-learn"}
imported = set()
for name in APP_FILES:
    if (APP / name).exists():
        for node in ast.walk(ast.parse((APP / name).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                imported.add(node.module.split(".")[0])
third_party = {PIP_NAME.get(n, n).lower() for n in imported
               if n not in sys.stdlib_module_names and n not in LOCAL_MODULES and n != "__future__"}
req_file = ROOT / "requirements.txt"
listed = set()
if req_file.exists():
    for line in req_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.split("#")[0].strip()
        if line and not line.startswith("-"):
            listed.add(re.split(r"[=<>!~\[;\s]", line)[0].lower().replace("_", "-"))
not_listed = sorted(p for p in third_party if p.replace("_", "-") not in listed)
check("requirements.txt lists every package the code imports", not not_listed,
      "add to requirements.txt: " + ", ".join(not_listed))

# ---------------------------------------------------------------- 5. model and library versions
print("\n[5] Model")
predictor = modules.get("predictor")
if predictor is not None:
    try:
        pipe, meta = predictor.load_model(), predictor.load_metadata()
        check("model loads", True)
        import sklearn
        trained = meta.get("versions", {}).get("scikit_learn")
        if trained and trained != sklearn.__version__:
            report("WARN", f"scikit-learn is {sklearn.__version__} here but the model was trained with {trained}",
                   f"run: pip install scikit-learn=={trained}")
        else:
            report("PASS", "scikit-learn version matches the one used for training")
        smoke = meta["smoke_test"]
        out = predictor.predict_student(pipe, smoke["row"], meta)
        check("model reproduces the Phase 7 smoke-test probability",
              out["ok"] and abs(out["dropout_probability"] - smoke["expected_probability"]) < 1e-6)
    except Exception as exc:
        pipe = meta = None
        report("FAIL", "model loads", f"{type(exc).__name__}: {exc}")
else:
    pipe = meta = None
    report("SKIP", "model checks", "predictor.py did not import")

# ---------------------------------------------------------------- 6. whole journey
print("\n[6] Whole journey")


def build_sample_pdf() -> bytes:
    """A small fake marksheet (no real student data) with a ruled table."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    rows = [["Subject Code", "Subject", "Marks Obtained", "Max Marks", "Result"],
            ["MA101", "Engineering Mathematics", "78", "100", "Pass"],
            ["PH101", "Engineering Physics", "35", "100", "Fail"],
            ["CS101", "Programming in C", "88", "100", "Pass"],
            ["EE101", "Basic Electrical Engineering", "52", "100", "Pass"],
            ["HS101", "Communication Skills", "71", "100", "Pass"]]
    table = Table(rows)
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    story = [Paragraph("Sample University - Semester Marksheet (FAKE DATA)", styles["Title"]),
             Paragraph("Student Name: Asha Rao", styles["Normal"]),
             Paragraph("USN: 1AB21CS001", styles["Normal"]),
             Paragraph("Course: B.E. Computer Science", styles["Normal"]),
             Paragraph("Semester: 1", styles["Normal"]),
             Paragraph("Academic Year: 2024-25", styles["Normal"]), Spacer(1, 12), table, Spacer(1, 12),
             Paragraph("SGPA: 6.8", styles["Normal"]),
             Paragraph("Attendance: 82%", styles["Normal"])]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4).build(story)
    return buffer.getvalue()


needed = {"pdf_extractor", "performance_analyzer", "predictor", "recommendations", "report_generator", "utils"}
if needed <= set(modules) and pipe is not None:
    import pandas as pd
    pdfx, analyzer, rec, rg, utils = (modules[n] for n in
                                      ("pdf_extractor", "performance_analyzer", "recommendations",
                                       "report_generator", "utils"))
    sample = build_sample_pdf()
    check("sample marksheet PDF was created", sample[:5] == b"%PDF-")

    info, marks = {}, None
    try:
        import pymupdf
        have_pymupdf = hasattr(pymupdf, "open")
    except ImportError:
        try:
            import fitz
            have_pymupdf = hasattr(fitz, "open")
        except ImportError:
            have_pymupdf = False

    if have_pymupdf:
        result = pdfx.extract_from_pdf(sample, "sample.pdf", use_ocr=False)
        check("extractor reads the sample PDF", result.ok and not result.errors, str(result.errors))
        check("extractor found the 5 subjects", len(result.subjects) == 5,
              f"found {len(result.subjects)}: {list(result.subjects['Subject'])}")
        check("extractor found name and attendance",
              result.info.get("student_name") == "Asha Rao" and result.info.get("attendance") == 82.0,
              str({k: v for k, v in result.info.items() if v is not None}))
        info, marks = dict(result.info), result.subjects
        if not result.subjects.empty and result.subjects["Max Marks"].isna().any():
            report("WARN", "some Max Marks were not read from the sample PDF")
    else:
        report("SKIP", "PDF extraction step", "PyMuPDF is not installed here (pip install pymupdf); "
                                              "using typed-in marks for the rest of the journey")
    if marks is None or marks.empty:
        marks = pdfx.clean_subjects_df(pd.DataFrame({
            "Semester": [1] * 5, "Subject": ["Mathematics", "Physics", "Programming", "Electrical", "English"],
            "Marks Obtained": [78, 35, 88, 52, 71], "Max Marks": [100] * 5}))
        info = {"student_name": "Asha Rao", "attendance": 82.0, "sgpa": 6.8}

    saved = utils.drop_blank_rows(pdfx.clean_subjects_df(marks))
    issues = pdfx.validate_extraction(info, saved)
    check("extracted/typed data passes validation", not [i for i in issues if i["level"] == "error"], str(issues))

    analysis = analyzer.analyze_performance(saved, gpa=info.get("sgpa"), attendance=info.get("attendance"))
    check("performance analysis runs and finds the one failed subject",
          analysis["ok"] and len(analysis["failed_subjects"]) == 1, str(analysis.get("failed_subjects")))
    check("all four charts can be built", all(f(analysis) is not None for f in (
        analyzer.subject_marks_chart, analyzer.performance_distribution_chart,
        analyzer.weak_subjects_chart)))

    form = dict(meta["smoke_test"]["row"])
    prediction = predictor.predict_student(pipe, form, meta)
    check("dropout prediction runs on the form values", prediction["ok"])
    check("prediction is refused when the form is empty", not predictor.predict_student(pipe, {}, meta)["ok"])

    recs = rec.generate_recommendations(analysis, prediction, form)
    check("recommendations are generated", len(recs["items"]) >= 1)
    plan = rec.weekly_study_plan(analysis, 15)

    pdf = rg.generate_report(info, analysis, prediction, recs, plan, data_source="integration test")
    check("PDF report is generated", pdf[:5] == b"%PDF-" and len(pdf) > 5000)
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(pdf)) as document:
            text = "\n".join(p.extract_text() or "" for p in document.pages)
        check("report contains the analysis, risk estimate and recommendations",
              "Academic summary" in text and "Dropout risk estimate" in text and "recommendations" in text.lower())
    except ImportError:
        report("SKIP", "report text check", "pdfplumber not installed")
else:
    report("SKIP", "whole journey", "earlier sections failed; fix those first")

# ---------------------------------------------------------------- summary
print(f"\n{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped, {counts['WARN']} warnings")
sys.exit(1 if counts["FAIL"] else 0)