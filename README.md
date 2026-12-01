# EduPredict

**Student Performance Analysis and Dropout Prediction System — Windows Desktop Application, FastAPI Backend, React Dashboard, and Machine Learning Pipeline.**

EduPredict helps educators and counsellors identify students at risk of dropping out or underperforming, analyze academic marksheets (including automated PDF extraction), and generate explainable recommendations and reports—all stored **100% locally** on Windows.

> **Disclaimer:** EduPredict is a statistical decision-support tool. Predicted probabilities and recommendations support educator judgment and must never independently determine a student's academic future.

---

## Core Modules

1. **Dashboard:** Live institutional KPIs, latest-per-student risk distribution (`Low`, `Medium`, `High`), daily prediction activity chart, date-range filters, active model overview, and quick actions.
2. **Student Management:** Full CRUD, search, department & semester filtering, sortable/paginated table, student profile drawer, duplicate ID protection, and CSV export.
3. **PDF Intelligence (Individual + Bulk):** Single-PDF analyzer plus multi-student PDF & multi-file PDF/Excel/CSV batch ingestion, magic-byte validation, OCR fallback (if Tesseract installed), duplicate detection, inline record correction, transactional bulk import, and CSV/Excel/PDF quality & failed-record exports.
4. **Dataset Management:** Registry of built-in UCI datasets and user-uploaded `.csv`/`.xlsx`/`.xls` files, schema profiling, missing-value & duplicate diagnostics, cleaning previews, stratified train/test split simulation, and CSV export.
5. **Dropout Prediction & History (Individual + Bulk):** Strict 20-feature validation against the trained `sem1` Logistic Regression pipeline across both manual entry and chunked bulk uploads (`.csv`/`.xlsx`/`.xls`/compatible `.pdf`) with column mapping, live progress tracking, idempotent retry, historical persistence, and CSV/Excel/PDF exports.
6. **Academic Performance Prediction (Individual + Bulk):** Dedicated, schema-isolated models trained on UCI Student Performance (`student-mat` & `student-por`) for `G3` final grade forecasting (`0–20` with RMSE uncertainty interval) and Pass/At-Risk classification, plus bulk UCI forecasting and bulk marksheet cohort evaluation without fabricating missing grades.
7. **Student Analytics:** Subject performance bands, semester progression trends, attendance threshold checks, database cohort comparison, and risk score history.
8. **AI Insights & Recommendations:** Deterministic, explainable institutional & individual recommendations quoting exact triggering values, plus an interactive weekly study planner.
9. **Reports & Exports:** Branded A4 PDF and CSV reports (individual student, institutional summary, dropout risk, model evaluation, dataset registry) built with ReportLab & Matplotlib.
10. **Model Performance:** Held-out test evaluation center with SVG ROC and Precision-Recall curves, interactive threshold confusion matrices, 9-model benchmark comparison, and feature importance.
11. **Notifications, Settings & About:** Deduplicated SQLite notifications, Dark/Light theme switching, persisted academic thresholds, local storage diagnostics, and verified academic references.

---

## Screenshots

### Desktop Application (React + FastAPI)
![EduPredict Desktop Dashboard](screenshots/desktop/01_dashboard.png)

![Install EduPredict Card on Dashboard](screenshots/desktop/02_dashboard_install.png)

### Original Core Modules (Streamlit)

| Home dashboard | Dropout prediction |
|---|---|
| ![Home dashboard](screenshots/01_home.png) | ![Prediction result](screenshots/03_prediction_result.png) |

| PDF upload and review | Performance analysis |
|---|---|
| ![PDF upload and review](screenshots/04_pdf_upload_review.png) | ![Analysis charts](screenshots/05_analysis_charts.png) |

| Recommendations | PDF report |
|---|---|
| ![Recommendations](screenshots/06_recommendations.png) | ![PDF report](screenshots/07_pdf_report.png) |

All screenshots use invented sample data.

---

## Architecture & Technology Stack

- **Desktop Shell:** `pywebview` (native Microsoft Edge WebView2) + PyInstaller (`EduPredict.exe`) + Inno Setup 6 (`EduPredict-Setup-1.0.0.exe`).
- **Frontend (`desktop/`):** React 19, TypeScript, Vite 8, Tailwind CSS 3, Lucide Icons, CSS design tokens (Dark & Light themes).
- **Backend (`backend/`):** FastAPI, Uvicorn, Pydantic, SQLite3 (`%USERPROFILE%\.edupredict\edupredict.db`), idempotent startup migrations.
- **ML & PDF (`app/`, `ml/`, `models/`):** Scikit-learn `1.9.1`, Pandas, NumPy, Joblib, PyMuPDF, pdfplumber, ReportLab, Matplotlib, OpenPyXL.
- **Legacy Streamlit App (`app/app.py`):** Preserved intact (`streamlit run app/app.py`).

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md), and [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md).

---

## Model & Dataset Summary

### Dropout Prediction Model (`models/dropout_pipeline_sem1.joblib`)
- **Dataset:** [UCI Predict Students' Dropout and Academic Success](https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success) (4,424 rows; stratified 80/20 split: 3,539 train / 885 test).
- **Selected Model:** Logistic Regression (`class_weight="balanced"`) on 20 enrollment + 1st-semester features.
- **Held-Out Test Metrics (`n = 885`):** `ROC-AUC = 0.912`; at alert threshold `0.40`: `Recall = 0.852`, `Precision = 0.680`; at `0.50`: `Accuracy = 0.858`, `Recall = 0.810`, `Precision = 0.762`, `F1 = 0.785`.

### Academic Performance Models (`models/academic_performance_metadata.json`)
Trained separately on `data/processed/student_math_clean.csv` (395 rows) and `data/processed/student_por_clean.csv` (649 rows) via `ml/training/train_academic_model.py` (never merging datasets due to 382 shared students):
- **Math Early (no G1/G2, `n_test = 79`):** Gradient Boosting Regressor (`RMSE = 3.861`), Logistic Regression Classifier (`ROC-AUC = 0.727`).
- **Math Mid-Term (with G1/G2, `n_test = 79`):** Random Forest Regressor (`RMSE = 1.245`), Gradient Boosting Classifier (`ROC-AUC = 0.976`).
- **Portuguese Early (no G1/G2, `n_test = 130`):** Gradient Boosting Regressor (`RMSE = 2.917`), Random Forest Classifier (`ROC-AUC = 0.834`).
- **Portuguese Mid-Term (with G1/G2, `n_test = 130`):** Ridge Regression (`RMSE = 1.474`), Random Forest Classifier (`ROC-AUC = 0.951`).

See [docs/ML_METHODOLOGY.md](docs/ML_METHODOLOGY.md) and [docs/DATASET_DOCUMENTATION.md](docs/DATASET_DOCUMENTATION.md).

---

## Development Setup & Windows Packaging

### Run Backend & Frontend in Development
```powershell
cd C:\Users\adith\EduPredict
python -m uvicorn backend.main:app --reload
```
In a second terminal:
```powershell
cd C:\Users\adith\EduPredict\desktop
npm install
npm run dev
```
- Frontend: `http://127.0.0.1:5173`
- Backend Swagger UI: `http://127.0.0.1:8000/docs`

### Build Windows Desktop App & Installer
```powershell
cd C:\Users\adith\EduPredict
powershell -ExecutionPolicy Bypass -File .\packaging\build_windows.ps1
```
Outputs `dist_app/EduPredict/EduPredict.exe` and `dist_installer/EduPredict-Setup-1.0.0.exe`.
The Dashboard also includes a live **Install EduPredict** card (serving `/api/system/installer/download` in browser mode, or showing **EduPredict is installed** in desktop mode) plus an **Installation Guide** modal. See [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md) for Windows Smart App Control and troubleshooting details.

---

## Testing
```powershell
# Backend, ML, PDF, and Bulk + End-to-End Integration tests
python -m pytest tests/test_model_loading.py tests/test_pdf_extractor.py tests/backend/test_api.py tests/integration/test_end_to_end.py tests/integration/test_bulk_workflows.py -v

# Standalone phase tests
python tests/test_phase9_10.py
python tests/test_phase11.py
python tests/test_phase12.py
python tests/test_phase13_utils.py
python tests/test_phase14_integration.py
python tests/test_phase15_pdf.py

# Frontend tests & production build
cd desktop
npm test
npm run build
```

---

## Research References & License
- Temilade, O. A., et al. (2026). *Edupredict: A Comparative Data Analytics Framework for Student Academic Performance Prediction Using Machine Learning Algorithms.* DOI: `10.5281/zenodo.22981408`.
- Kumar, M., Singh, A. J., & Handa, D. (2017). *Literature Survey on Educational Dropout Prediction.* IJEME, 7(2), 8–19. DOI: `10.5815/ijeme.2017.02.02`.
- Realinho, V., et al. (2021). *Predict Students' Dropout and Academic Success.* UCI ML Repository. DOI: `10.24432/C5MC89`.
- Cortez, P., & Silva, A. (2008). *Using Data Mining to Predict Secondary School Student Performance.* FUBUTEC 2008.

See [docs/research/REFERENCES.md](docs/research/REFERENCES.md) and [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md). Released under the [MIT License](LICENSE).
