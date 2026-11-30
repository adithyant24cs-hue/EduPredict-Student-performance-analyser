# EduPredict API Documentation

All endpoints are served under `/api` by FastAPI (`backend/main.py`). Interactive Swagger documentation is available at `http://127.0.0.1:8000/docs` in development mode.

## System & Health
- `GET /api/health` — Returns backend status, app version, and SQLite connectivity.
- `GET /api/about` — Returns application metadata, tech stack, dataset citations, research references, and limitations.

## Dashboard
- `GET /api/dashboard/summary?days=<int>` — Returns total students, latest-per-student risk distribution (`Low`/`Medium`/`High`), all-prediction average probability, daily activity series, recent predictions, recent registrations, department counts, and active model overview.

## Student Management
- `GET /api/students` — Supports `search`, `department`, `semester`, `sort_by`, `sort_dir`, `limit`, `offset`.
- `POST /api/students` — Register student (409 on duplicate `student_id`, 422 on validation errors).
- `GET /api/students/{student_id}` — Detailed student profile, academic records, and prediction history.
- `PUT /api/students/{student_id}` — Update student metadata.
- `DELETE /api/students/{student_id}` — Delete student and cascaded records.
- `GET /api/students/export` — Formula-safe CSV export of filtered students.

## PDF Intelligence
- `POST /api/pdf/analyze` — Multipart `.pdf` upload + `use_ocr` flag; validates magic bytes/size/pages, renders PNG previews, extracts student metadata and subject table, and returns a data quality report.
- `POST /api/pdf/validate` — Re-validates edited student metadata and subject rows.
- `POST /api/pdf/import` — Persists confirmed records into `students` and `academic_records` inside a transaction.
- `POST /api/pdf/batch-predict` — Validates 20-feature compatibility before running batch dropout estimates.
- `GET /api/pdf/documents` — Lists uploaded PDF documents.
- `GET /api/pdf/documents/{document_id}/report?format=pdf|json` — Downloads PDF or JSON extraction quality report.
- `DELETE /api/pdf/documents/{document_id}` — Removes uploaded PDF file and database entry.

## Dataset Management
- `GET /api/datasets` — Lists built-in benchmark and uploaded datasets.
- `POST /api/datasets/upload` — Uploads `.csv`, `.xlsx`, or `.xls` (max 25 MB) and computes schema profile.
- `GET /api/datasets/{dataset_id}/preview` — Paginated row preview.
- `GET /api/datasets/{dataset_id}/profile` — Column types, missingness, duplicate count, target distribution.
- `PUT /api/datasets/{dataset_id}/config` — Updates target column, description, or version.
- `POST /api/datasets/{dataset_id}/clean-preview` — Simulates duplicate/missing row removal.
- `POST /api/datasets/{dataset_id}/split-preview` — Simulates stratified train/test split.
- `GET /api/datasets/{dataset_id}/export` — Exports dataset as CSV.
- `DELETE /api/datasets/{dataset_id}` — Deletes uploaded datasets (protects built-in datasets with HTTP 403).

## Dropout & Academic Prediction
- `GET /api/predictions/schema` — Returns the 20-feature dropout form specification, allowed codes, numeric ranges, and labeled smoke-test row.
- `POST /api/predictions/dropout?student_id=<id>` — Validates all 20 features strictly and computes dropout probability, risk level, and drivers; saves history when `student_id` is supplied.
- `POST /api/predictions/dropout/batch` — Batch predictions across complete 20-feature records.
- `GET /api/predictions/history` — Filterable, sortable, paginated prediction history.
- `GET /api/predictions/history/export` — CSV export of prediction history.
- `GET /api/academic-prediction/schema` — Returns Math & Portuguese `early` and `midterm` schemas and held-out metrics.
- `POST /api/academic-prediction/predict?subject=math|portuguese&feature_set=early|midterm` — Predicts `G3` final grade (`0–20`), RMSE interval, and pass/at-risk probability.

## Analytics, Insights, Reports, Models, Notifications & Settings
- `GET /api/analytics/performance/{student_id}` — Subject/semester analysis, attendance checks, cohort comparison, risk history.
- `POST /api/analytics/records/{student_id}` / `DELETE /api/analytics/records/{record_id}` — Create or remove academic records.
- `GET /api/recommendations/{student_id}?hours_per_week=15` — Rule-based recommendations + weekly study plan.
- `GET /api/insights/overview` — Institutional patterns, attention list, weak subjects, and model risk indicators.
- `GET /api/reports` / `GET /api/reports/student/{student_id}` / `GET /api/reports/{institutional|dropout|model|dataset}?format=pdf|csv` / `DELETE /api/reports/{id}`.
- `GET /api/models/evaluation` — Held-out test metrics, ROC/PR curves, confusion matrices, threshold analysis, and academic model comparison.
- `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`, `DELETE /api/notifications/{id}`, `DELETE /api/notifications`.
- `GET /api/settings`, `PUT /api/settings`.
