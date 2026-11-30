# EduPredict — Feature Status Matrix

Last updated: 2026-11-30 (Phases 1–16 Complete)

| # | Module / Feature | Legacy (`app/`) | Backend (`backend/`) | Desktop UI (`desktop/`) | Overall Status |
|---|---|---|---|---|---|
| 1 | **Dashboard** | Streamlit Home | `GET /api/dashboard/summary` | `Dashboard.tsx` | **Complete** (KPIs, risk donut, activity bar chart, date filter, recent activity, model card, quick actions) |
| 2 | **Student Management** | Session-only | `GET/POST/PUT/DELETE /api/students`, `/export` | `Students.tsx` | **Complete** (CRUD, search, dept/sem filters, sort, pagination, profile modal, CSV export, confirmation dialog) |
| 3 | **PDF Intelligence** | `pdf_extractor.py` | `/api/pdf/analyze`, `/validate`, `/import`, `/batch-predict`, `/documents` | `PdfIntelligence.tsx` | **Complete** (drag-drop, magic-byte/size/page validation, PNG page preview, quality report, editable mapping, confirm-import, PDF report, delete) |
| 4 | **Dataset Management** | CLI scripts | `/api/datasets/*` | `Datasets.tsx` | **Complete** (registry, CSV/Excel upload, profiling, preview, cleaning & stratified split simulations, export, delete) |
| 5 | **Dropout Prediction** | `predictor.py` | `GET /api/predictions/schema`, `POST /api/predictions/dropout`, `/batch` | `DropoutPrediction.tsx` | **Complete** (20-feature schema validation, drivers, explanation, optional student link, smoke test button) |
| 6 | **Academic Performance Prediction** | None | `/api/academic-prediction/schema`, `/predict` | `AcademicPrediction.tsx` | **Complete** (separate Math & Portuguese `G3` early/midterm models, RMSE interval, pass/at-risk classification) |
| 7 | **Student Analytics** | `performance_analyzer.py` | `/api/analytics/performance/{id}`, `/records/{id}` | `StudentAnalytics.tsx` | **Complete** (subject bands, semester trends, attendance check, cohort comparison, risk history, record add/delete) |
| 8 | **AI Insights & Recommendations** | `recommendations.py` | `/api/insights/overview`, `/api/recommendations/{id}` | `AiInsights.tsx` | **Complete** (institutional attention list, weak subjects, transparent rule-based advice + study hours slider) |
| 9 | **Prediction History** | Session-only | `/api/predictions/history`, `/export` | `PredictionHistory.tsx` | **Complete** (search, risk filter, sort, pagination, detail modal, CSV export) |
| 10 | **Reports & Exports** | `report_generator.py` | `/api/reports/*` | `Reports.tsx` | **Complete** (individual student PDF + institutional, dropout, model, dataset PDF/CSV reports + audit log) |
| 11 | **Model Performance** | `utils.py` | `GET /api/models/evaluation` | `ModelPerformance.tsx` | **Complete** (held-out ROC/PR curves, threshold confusion matrices, 9-model benchmark, feature importance, academic models tab) |
| 12 | **Notifications** | None | `/api/notifications/*` | `Notifications.tsx` + Topbar badge | **Complete** (deduped triggers for high-risk, registrations, imports; unread filter, mark read, clear) |
| 13 | **Settings** | Session sliders | `/api/settings` | `Settings.tsx` | **Complete** (Dark/Light theme, persisted academic thresholds, notification toggles, storage info) |
| 14 | **About EduPredict** | README | `GET /api/about` | `About.tsx` | **Complete** (objectives, stack, dataset citations, verified research references, limitations & disclaimers) |
| 15 | **Windows Desktop Packaging** | N/A | FastAPI static + API | `pywebview` + PyInstaller + Inno Setup | **Complete** (`EduPredict.exe` + `EduPredict-Setup-1.0.0.exe` installer) |
