# EduPredict Architecture

## Current Verified Stack
- **Frontend:** React 19 (`19.3.1`), TypeScript, Vite (`8.4.0`), Tailwind CSS (`3.4.19`), CSS design tokens (`desktop/src/styles/tokens.css`).
- **Backend:** Python `3.14.6`, FastAPI, Uvicorn (`0.54.0`), Pydantic, SQLite3 (`~/.edupredict/edupredict.db`).
- **Core ML & Analytics:** Scikit-learn (`1.9.1`), Pandas (`3.1.1`), NumPy (`2.5.5`), Joblib (`1.6.0`), PyMuPDF (`2.2`), pdfplumber (`0.11.11`), ReportLab (`5.1.2`), Matplotlib (`3.11.2`).
- **Legacy UI:** Streamlit (`app/app.py`) preserved intact for reference.

## Logical Architecture

```text
+-------------------------------------------------------------------+
|  Windows Desktop Shell (WebView2 / Electron / Tauri Host)         |
|  - Manages backend lifecycle (start on dynamic/free localhost     |
|    port, health polling, graceful shutdown on exit)               |
|  - Hosts production React bundle (desktop/dist/)                  |
+---------------------------------+---------------------------------+
                                  | HTTP (127.0.0.1:<port>/api)
                                  v
+-------------------------------------------------------------------+
|  FastAPI Backend (backend/main.py)                                |
|  - Routes: health, dashboard, students, pdf, datasets,            |
|            predictions, academic_prediction, analytics,           |
|            insights, reports, models, notifications, settings     |
|  - Services: wrap app/* modules + ML inference + DB transactions  |
|  - Storage: SQLite (~/.edupredict/edupredict.db) + safe uploads  |
+---------------------------------+---------------------------------+
                                  |
         +------------------------+------------------------+
         v                                                 v
+-------------------------------+        +-------------------------------+
|  ML Artifacts (models/)       |        |  Core Python Modules (app/)   |
|  - dropout_pipeline_sem1      |        |  - pdf_extractor.py           |
|  - academic_perf_* (Phase 8)  |        |  - performance_analyzer.py    |
|  - metadata & eval artifacts  |        |  - predictor.py               |
+-------------------------------+        |  - recommendations.py         |
                                         |  - report_generator.py        |
                                         +-------------------------------+
```

## Proposed Final Windows Desktop Architecture

### Packaging Options Evaluated
1. **Option A — Tauri 2 + PyInstaller Sidecar + NSIS:** Originally sketched in `docs/ARCHITECTURE.md`. Requires installing Rust (`rustc`/`cargo`), MSVC Build Tools, and NSIS on Windows. Lightest shell (~10 MB + Python sidecar), native WebView2.
2. **Option B — PyInstaller FastAPI Executable + Electron (`electron-builder` NSIS) or `pywebview` + Inno Setup:**
   - `pywebview` uses the already-installed Microsoft Edge WebView2 (`158.0.4370.45`) with zero Rust/Node runtime overhead, bundling Python + FastAPI + React `dist/` via PyInstaller into a single folder/installer with Inno Setup or NSIS.
   - Electron + `electron-builder` requires no Rust compiler, bundles cleanly with NSIS installer on Windows, and spawns the PyInstaller-compiled `edupredict-backend.exe` sidecar cleanly with deterministic health checks and shutdown hooks.
3. **Selected Strategy:** Package the FastAPI backend + ML models + static `desktop/dist` React build with **PyInstaller** (`packaging/pyinstaller/`) and evaluate installing Inno Setup / NSIS (via `winget`) + `pywebview` or Tauri/Electron in Phase 14 so the user gets a true `.exe` Windows installer with Start Menu & Desktop shortcuts, automatic backend startup on a free localhost port, clean shutdown, and zero terminal windows.

## Security & Data Privacy Rules
1. All student data stays local (`EDUPREDICT_DATA_DIR`, defaulting to `%USERPROFILE%\.edupredict`).
2. Bind FastAPI strictly to `127.0.0.1`.
3. Validate uploaded files by magic bytes, extension, and size limits; reject path traversal (`Path.resolve()` checks); never execute uploaded files.
4. No sensitive personal student details in application logs or API error traces.
5. External LLM integrations (if configured in Phase 10) must be opt-in and never hardcode credentials.
