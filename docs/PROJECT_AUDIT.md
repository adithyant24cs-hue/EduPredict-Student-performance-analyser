# EduPredict — Repository Audit (Phase 1)

**Audit Date:** 2026-11-30  
**Repository Path:** `C:\Users\adith\EduPredict`  
**Active Git Branch:** `main` (`b9deaa6`, diverged from `origin/main` `f891f44` by 1 commit each; merge in progress with `.devcontainer/devcontainer.json` staged)

---

## 1. Executive Summary

EduPredict began as a well-engineered, modular **Streamlit** application (`app/`) with a trained **Scikit-learn 1.9.1** Logistic Regression dropout pipeline (`models/dropout_pipeline_sem1.joblib`), a thorough PDF marksheet extractor (`app/pdf_extractor.py`), an academic performance analyzer (`app/performance_analyzer.py`), a rule-based recommendation engine (`app/recommendations.py`), and a ReportLab PDF report generator (`app/report_generator.py`).

In commit `b9deaa6`, scaffolding was added to migrate EduPredict into a **Windows Desktop Application** using **FastAPI + SQLite (`backend/`)** and **React 19 + TypeScript + Vite + Tailwind CSS (`desktop/`)** with planned **Tauri 2 + PyInstaller** packaging (`desktop/src-tauri/`, `packaging/`).

Currently:
- The legacy Python engine (`app/`) and its 7 standalone test scripts work well (6/7 suites pass; 1 older test `tests/test_model_loading.py` has a stale import).
- The FastAPI backend (`backend/`) has 9 working endpoints covering health, student list/create, dropout prediction + history, dashboard summary, academic performance/records, and recommendations.
- The React frontend (`desktop/`) builds cleanly (`npm run build` succeeds in ~309 ms), but only renders a single **Dashboard** page; the remaining 13 sidebar navigation items are non-interactive buttons, and no client pages exist for Students, PDF Intelligence, Datasets, Predictions, Analytics, AI Insights, Reports, Model Performance, Notifications, Settings, or About.
- `desktop/src-tauri/` and `packaging/` directories are completely empty, and Rust/Cargo, PyInstaller, NSIS, Inno Setup, and Tesseract OCR are not currently installed on the host machine (Node v24.15.0, npm 11.12.1, Edge WebView2 158.0.4370.45, and `winget` are available).

---

## 2. Git & Workspace State

- **Current Branch:** `main` at `b9deaa6` (*"Checkpoint: EduPredict backend and React dashboard integration"*).
- **Merge State:** `MERGE_HEAD` active from `git pull --no-rebase origin main`; `.devcontainer/devcontainer.json` is staged (`Changes to be committed`). No unresolved conflicts remain.
- **Untracked Files (Must Preserve):**
  - `data/raw/student-mat.csv`
  - `data/raw/student-merge.R`
  - `data/raw/student-por.csv`
  - `data/raw/student.txt`
- **Live SQLite Database:** Located at `C:\Users\adith\.edupredict\edupredict.db` (61,440 bytes; backup `edupredict_before_academic_migration.db` also present).
  - `students`: 2 rows (`TEST001` Test Student, `TEST002` Rahul Kumar)
  - `academic_records`: 1 row (`student_id=1`, Mathematics, 85/100, attendance 90%)
  - `predictions`: 3 rows (all for `student_id=1`, `risk_score=0.06192641648334391`, `risk_level='Low'`, `model_version='sem1-logistic-regression'`)
  - `recommendations`, `uploaded_documents`, `reports`, `model_versions`, `notifications`, `app_settings`: 0 rows each.

---

## 3. Codebase Inventory

### 3.1 Python Legacy / Core Engine (`app/`)
| File | Size / Lines | Purpose & Status |
|---|---|---|
| `app/app.py` | 28,948 B | Legacy Streamlit 6-page UI (reference only; preserve) |
| `app/pdf_extractor.py` | 643 lines | Robust PyMuPDF + pdfplumber + optional Tesseract OCR marksheet parser; in-memory validation (`MAX_FILE_MB=10`, `MAX_PAGES=40`) |
| `app/performance_analyzer.py` | 472 lines | Subject/semester stats, bands (`Fail`/`Weak`/`Average`/`Good`), GPA/attendance checks, Plotly figures |
| `app/predictor.py` | 363 lines | Loads `dropout_pipeline_sem1.joblib` + `model_metadata.json`, enforces all 20 features, computes per-student numeric drivers |
| `app/recommendations.py` | 255 lines | Explainable rule-based advice + proportional weekly study plan |
| `app/report_generator.py` | 519 lines | ReportLab + Matplotlib in-memory A4 PDF student report generator |
| `app/utils.py` | 286 lines | Code labels, form spec builder from metadata, model-comparison table/charts |
| `app/theme.py` | 15,895 B | Streamlit CSS theme |

### 3.2 FastAPI Backend (`backend/`)
| File | Status | Notes |
|---|---|---|
| `backend/main.py` | Working | FastAPI app v1.0.0, CORS for `:5173`, mounts 5 routers under `/api` |
| `backend/core/config.py` | Working | `EDUPREDICT_DATA_DIR` -> `~/.edupredict/edupredict.db` |
| `backend/database/connection.py` | Working | SQLite connection with `Row` factory & `PRAGMA foreign_keys = ON` |
| `backend/database/schema.sql` | **Schema Drift** | Missing `max_marks REAL` column in `academic_records` (present in live DB via manual migration, missing in `schema.sql`) |
| `backend/database/init_db.py` | Working | Runs `schema.sql` |
| `backend/schemas/student.py` | Partial | Only `StudentCreate`; lacks `StudentUpdate` & response schemas |
| `backend/schemas/academic.py` | Working | `AcademicRecordCreate` with `marks <= max_marks` validator |
| `backend/api/routes/health.py` | Working | `GET /api/health` |
| `backend/api/routes/students.py` | Partial | `GET /api/students`, `POST /api/students` only; missing GET by ID, PUT, DELETE, search/filter/pagination |
| `backend/api/routes/predictions.py` | Partial | `POST /api/predictions/dropout`, `GET /api/predictions/history`; missing model metadata/form-spec endpoint, batch predict, delete/detail |
| `backend/api/routes/dashboard.py` | Working | `GET /api/dashboard/summary` (latest prediction per student + overall avg) |
| `backend/api/routes/analytics.py` | **Buggy / Messy** | `GET /api/analytics/performance/{id}`, `POST /api/analytics/records/{id}`, `GET /api/recommendations/{id}`; contains duplicate imports at lines 114, 142–145 |
| `backend/services/analytics_service.py` | **Buggy** | Does not pass `attendance` to `analyze_performance()`; raw `NaN` in `clean_df` (`Semester=None`) can break JSON serialization |
| `backend/services/prediction_service.py` | Working | Wraps `app.predictor`; `get_prediction_features()` defined but no route exposes it |
| `backend/services/recommendation_service.py` | Working | Wraps `app.recommendations` + `weekly_study_plan`; does not include dropout prediction or student inputs yet |
| `backend/services/api.ts.py` | **Artifact/Clutter** | Misplaced TypeScript file (`api.ts`) copied into `backend/services/` |
| `backend/**/*.bak*` | **Clutter** | 8 `.bak`/`.bak2` backup files inside `backend/` |

### 3.3 React Frontend (`desktop/`)
- **Dependencies:** `react@^19.3.1`, `react-dom@^19.3.1`, `tailwindcss@^3.4.19`, `typescript@^7.0.2`, `vite@^8.4.0`. No icon library (`lucide-react`), chart library, or router installed yet.
- **Pages:** Only `src/pages/Dashboard.tsx` (235 lines) exists.
- **Components:** `AppSidebar.tsx`, `Topbar.tsx`, `MainLayout.tsx`, `StatCard.tsx`, `Card.tsx`, `Badge.tsx`, `Button.tsx`, `Input.tsx`, `Modal.tsx`, `ChartCard.tsx`.
- **Styles:** `tokens.css` defines dark (`:root`) and light (`[data-theme="light"]`) CSS custom properties, but components hardcode Tailwind `slate-*` classes instead of using CSS tokens, and no theme toggle exists.

### 3.4 Packaging & ML Directories
- `desktop/src-tauri/icons/`, `desktop/src-tauri/src/`: Empty.
- `packaging/pyinstaller/`, `packaging/windows/`: Empty.
- `ml/evaluation/`, `ml/explainability/`, `ml/models/`, `ml/training/`: Empty (ML code currently lives in `scripts/train_and_save_model.py` and `notebooks/`).
- `tests/backend/`, `tests/frontend/`, `tests/integration/`: Empty.

---

## 4. Bugs & Technical Risks Identified

1. **`schema.sql` vs Live DB Drift (Critical):** `academic_records` in `schema.sql` omits `max_marks REAL`, whereas `backend/api/routes/analytics.py` inserts `max_marks` and the live DB has it. Fresh DB initialization would fail on `POST /api/analytics/records/{student_id}`.
2. **`NaN` JSON Serialization Risk in `analytics_service.py`:** `clean_df.to_dict(orient="records")` and `semester_summary.to_dict(orient="records")` retain `float('nan')` when `Semester` is `None`, causing Starlette/FastAPI JSON encoding errors (`Out of range float values are not JSON compliant`).
3. **Dropped Attendance in `analytics_service.py`:** `attendance` is queried from `academic_records` on line 28, but never passed to `analyze_performance(...)`.
4. **Corrupt/Duplicate Dataset Headers in `datasets/`:** `datasets/data.csv` and `datasets/dropout_raw.csv` have a trailing `\t` on `"Daytime/evening attendance\t"`, whereas `data/processed/dropout_clean.csv` is properly stripped (`"Daytime/evening attendance"`).
5. **Broken Test `tests/test_model_loading.py`:** Imports `load_metadata, load_model, environment_warnings` from `app.utils`, which no longer exports them (`load_model`/`load_metadata` moved to `app/predictor.py`).
6. **Hardcoded `MODEL_VERSION` in `predictions.py`:** `MODEL_VERSION = "sem1-logistic-regression"` is hardcoded instead of read from metadata/registry.
7. **Empty `desktop/src-tauri/` & Missing Toolchain:** Rust (`rustc`/`cargo`), `pyinstaller`, `NSIS`/`Inno Setup`, and `Tesseract` are not installed on this machine. Packaging strategy must either install PyInstaller + Inno Setup/NSIS (or Electron/Tauri toolchain) and bundle cleanly.
8. **Hardcoded Dark Palette in UI Components:** `StatCard`, `Card`, `AppSidebar`, `Topbar`, `Dashboard` use `bg-slate-900`, `text-white`, etc. instead of `var(--surface)` / `var(--text-primary)` from `tokens.css`, blocking light-theme support.
9. **Backup/Clutter Files:** `backend/**/*.bak*`, `backend/services/api.ts.py`, duplicate imports in `backend/api/routes/analytics.py`.
10. **Strict `scikit-learn==1.9.1` Coupling:** `models/dropout_pipeline_sem1.joblib` was pickled with `scikit-learn 1.9.1`, `numpy 2.5.5`, `pandas 3.1.1`, `python 3.14.6`. Any packaged Python runtime must use the exact venv environment.

---

## 5. Dataset Compatibility Report

| Dataset File(s) | Rows | Cols | Target | Schema / Notes |
|---|---|---|---|---|
| `data/processed/dropout_clean.csv` | 4,424 | 37 | `Target` (`Graduate`: 2,209; `Dropout`: 1,421; `Enrolled`: 794) | UCI Dataset 697 (*Predict Students' Dropout and Academic Success*). Cleaned headers, 0 nulls. Powers `dropout_pipeline_sem1.joblib` (20 `sem1` features). |
| `datasets/data.csv`, `datasets/dropout_raw.csv` | 4,424 | 37 | `Target` | Raw copies of UCI 697. Note trailing `\t` on `Daytime/evening attendance\t` and typo `Nacionality`. |
| `data/raw/student-mat.csv`, `data/processed/student_math_clean.csv` | 395 | 33 / 34 | `G3` (0–20, mean 10.42, 38 zeros) | UCI Student Performance (Mathematics). Portuguese secondary school demographic, family, behavioral, `G1`, `G2`, `G3`. |
| `data/raw/student-por.csv`, `data/processed/student_por_clean.csv` | 649 | 33 / 34 | `G3` (0–20, mean 11.91, 15 zeros) | UCI Student Performance (Portuguese). Same 33 attributes; 382 overlapping students documented in `student-merge.R` / `student.txt`. |

**Compatibility Rule:** The dropout dataset (higher education, 36 features) and the `student-mat`/`student-por` datasets (secondary school, 32 features + `G3`) are **completely incompatible schemas**. They must use separate preprocessing pipelines, separate dataset registry entries, and separate models (`Dropout Prediction` vs `Academic Performance Prediction`), with strict leakage protection (e.g., evaluating `G3` both with and without `G1`/`G2` clearly labeled, and never merging `student-mat` and `student-por` naively due to 382 overlapping students).

---

## 6. Test Execution Baseline (Verified 2026-11-30)

- `tests/test_phase9_10.py`: **19 passed, 0 failed**
- `tests/test_phase11.py`: **17 passed, 0 failed**
- `tests/test_phase12.py`: **11 passed, 0 failed**
- `tests/test_phase13_utils.py`: **16 passed, 0 failed**
- `tests/test_phase14_integration.py`: **46 passed, 0 failed, 0 skipped**
- `tests/test_phase15_pdf.py`: **28 passed, 0 failed, 1 skipped** (OCR skipped because Tesseract is not installed)
- `tests/test_pdf_extractor.py`: **Passed (exit 0)**
- `tests/test_model_loading.py`: **Failed (`ImportError` on `app.utils.load_metadata`)**
- `desktop/` (`npm run build`): **Passed (`tsc -b && vite build` in 309 ms)**
