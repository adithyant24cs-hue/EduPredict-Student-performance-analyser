# EduPredict User Guide

## 1. Getting Started
Launch **EduPredict** from the Windows Start Menu or Desktop shortcut (or via local dev servers). All student records, uploaded PDFs, datasets, and predictions are stored locally on your PC.

## 2. Core Workflows
- **Dashboard:** Review total registered students, latest-per-student risk distribution (`Low`, `Medium`, `High`), prediction activity over time, recent registrations, and active model metrics. Use the date-range selector (`All time`, `7`, `30`, `90` days) to filter activity.
- **Student Management:** Add, search, filter by department/semester, edit, view full profiles, export CSV rosters, and delete students (with confirmation).
- **PDF Intelligence (Individual + Bulk):** Switch between **Individual PDF**, **Bulk PDF / Excel / CSV**, and **Batch History**. Supports single marksheets (max 10 MB, 40 pages), multi-student PDFs, multi-file PDF batches, and Excel/CSV marksheets (up to 50 MB/file, 50 files, 500 PDF pages, 50,000 rows via `EDUPREDICT_BULK_*` env settings). Review detected student records, edit missing IDs/marks inline, import selected/validated rows, and export CSV/Excel/PDF or failed-record reports.
- **Dataset Management:** Inspect built-in UCI benchmark datasets or upload your own `.csv` / `.xlsx` files. View column data types, missingness, duplicates, target distributions, cleaning previews, and stratified train/test split simulations.
- **Dropout Prediction & History (Individual + Bulk):** Use **Individual Prediction** to score one student across the exact 20 required features, or **Bulk Prediction** to upload `.csv`, `.xlsx`, `.xls`, or compatible `.pdf` cohorts using downloadable templates (`data/templates/`). Auto-maps columns, verifies strict 20-feature compatibility (explicitly rejecting marksheet-only PDFs missing enrollment/sem1 features), tracks live chunk progress, allows retrying failed rows without duplicate predictions, and exports CSV/Excel/PDF reports.
- **Academic Prediction (Individual + Bulk):** Forecast `G3` (`0–20` scale) individually across Math/Portuguese (`early` or `midterm`), or switch to **Bulk Academic Analysis** to run either UCI `G3` batch forecasting or multi-student Marksheet Cohort Evaluation (never fabricating `G3` when only semester marks are supplied).
- **Student Analytics & AI Insights:** Track subject performance bands, semester trends, cohort comparisons, rule-based intervention recommendations, and interactive weekly study plans.
- **Reports & Model Performance:** Download branded PDF or CSV reports (individual student, institutional summary, dropout risk, model performance, dataset registry) and inspect held-out ROC/PR curves and confusion matrices.
- **Settings & Notifications:** Toggle Dark/Light themes, configure institutional pass/weak/attendance thresholds, manage alert preferences, and monitor unread notifications.
