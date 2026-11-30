# EduPredict User Guide

## 1. Getting Started
Launch **EduPredict** from the Windows Start Menu or Desktop shortcut (or via local dev servers). All student records, uploaded PDFs, datasets, and predictions are stored locally on your PC.

## 2. Core Workflows
- **Dashboard:** Review total registered students, latest-per-student risk distribution (`Low`, `Medium`, `High`), prediction activity over time, recent registrations, and active model metrics. Use the date-range selector (`All time`, `7`, `30`, `90` days) to filter activity.
- **Student Management:** Add, search, filter by department/semester, edit, view full profiles, export CSV rosters, and delete students (with confirmation).
- **PDF Intelligence:** Drag and drop a student marksheet `.pdf` (max 10 MB, max 40 pages). Inspect the page preview and data quality report, edit any extracted student details or subject marks, re-validate, and click **Confirm & Import to Database**. Scanned PDFs require Tesseract OCR; if Tesseract is not installed, EduPredict reports this clearly rather than guessing marks.
- **Dataset Management:** Inspect built-in UCI benchmark datasets or upload your own `.csv` / `.xlsx` files. View column data types, missingness, duplicates, target distributions, cleaning previews, and stratified train/test split simulations.
- **Dropout Prediction & History:** Select a registered student (or run an unsaved estimate), fill all 20 required fields, and view the predicted dropout score, risk tier, explanation, and drivers. All linked runs are preserved chronologically in **Prediction History**.
- **Academic Prediction:** Choose Mathematics or Portuguese and Early Warning (no `G1`/`G2`) vs Mid-Term (`G1`/`G2` included) to forecast final grade (`G3` on 0–20 scale) with RMSE interval and at-risk classification.
- **Student Analytics & AI Insights:** Track subject performance bands, semester trends, cohort comparisons, rule-based intervention recommendations, and interactive weekly study plans.
- **Reports & Model Performance:** Download branded PDF or CSV reports (individual student, institutional summary, dropout risk, model performance, dataset registry) and inspect held-out ROC/PR curves and confusion matrices.
- **Settings & Notifications:** Toggle Dark/Light themes, configure institutional pass/weak/attendance thresholds, manage alert preferences, and monitor unread notifications.
