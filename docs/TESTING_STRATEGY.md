# EduPredict — Testing Strategy

## 1. Test Tiers

### 1.1 Existing Core Engine Tests (`tests/`)
- `tests/test_pdf_extractor.py` (Pytest)
- `tests/test_phase9_10.py` (Performance analyzer & predictor)
- `tests/test_phase11.py` (Recommendations & study plan)
- `tests/test_phase12.py` (ReportLab PDF generation)
- `tests/test_phase13_utils.py` (Form spec & model comparison metadata)
- `tests/test_phase14_integration.py` (Cross-module integration)
- `tests/test_phase15_pdf.py` (15+ real & malformed sample PDF scenarios)
- `tests/test_model_loading.py` (Needs import update from `app.utils` to `app.predictor`)

### 1.2 Backend API Tests (`tests/backend/`)
Using `pytest` + FastAPI `TestClient` against an isolated temporary `EDUPREDICT_DATA_DIR` SQLite DB (never touching `~/.edupredict/edupredict.db`):
- Health endpoint & version metadata
- Student CRUD: create, list, filter/search, duplicate `student_id` -> HTTP 409, update, delete (cascade behavior), missing fields -> HTTP 422
- Dropout prediction: valid smoke-test input -> `~0.0619`, missing features refused, invalid category codes refused, saving history & preserving prior records
- Academic performance prediction: schema validation, separate model evaluation & prediction checks
- Dashboard summary: exact latest-prediction-per-student counts vs all-prediction averages
- Academic records & analytics: `marks <= max_marks` validation, NaN-safe JSON responses, attendance inclusion
- PDF Intelligence: reject non-PDF/corrupt/oversized/password-protected PDFs, extract valid marksheet, confirm & import to DB, batch prediction compatibility check
- Dataset management: CSV/XLSX upload validation, profiling, cleaning preview, deletion
- Reports: individual PDF, institutional PDF/CSV non-empty valid output
- Notifications & Settings: trigger deduplication, mark read, persist settings

### 1.3 Frontend Component & UI Tests (`tests/frontend/` or `desktop/src/__tests__/`)
Using Vitest + React Testing Library (or Node test runner + Vite build verification):
- Page rendering across all 14 navigation views
- Navigation switching & active state
- Theme switching (`dark` <-> `light`)
- Form validation (missing required fields, invalid numbers)
- Loading, empty, and error banner states
- Production build (`npm run build` -> `tsc -b && vite build`)

### 1.4 End-to-End, Bulk Batch & Packaged Desktop Tests (`tests/integration/`)
- Full single-student flow (`tests/integration/test_end_to_end.py`): Register student -> upload PDF -> review & import records -> run prediction -> verify dashboard summary -> verify prediction history -> generate PDF report -> verify notifications.
- Bulk upload & batch processing (`tests/integration/test_bulk_workflows.py`): Single-student & multi-student PDFs, multi-file PDF/Excel/CSV ingestion, duplicate/missing-field checks, inline edit/retry without duplicate predictions, strict 20-feature dropout rejection of marksheet PDFs, 520-row multi-chunk execution, UCI + marksheet bulk academic analysis, CSV/Excel/PDF exports, and spoofed-file signature rejection.
- Packaged `.exe` / installer verification: install cleanly, launch without manual terminal, verify localhost backend starts, run UI smoke workflow, close app and verify backend process terminates.
