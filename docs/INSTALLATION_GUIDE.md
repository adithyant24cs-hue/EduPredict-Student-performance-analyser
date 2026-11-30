# EduPredict Installation Guide

## Option 1 — Windows Desktop App & Installer

### Direct Desktop Launch (Recommended on Smart App Control PCs)
Because Windows 11 **Smart App Control** (`SmartAppControlState = On`) blocks unsigned locally built `.exe` binaries until code-signed, you can launch the exact same native Edge WebView2 desktop window + local FastAPI server directly via your signed `python.exe`:
```powershell
cd C:\Users\adith\EduPredict
python packaging\desktop_launcher.py
```
No manual multi-terminal setup is needed: `desktop_launcher.py` starts FastAPI (serving `desktop/dist/` and `/api/*`) on an available `127.0.0.1` port, checks `/api/health`, opens the WebView2 desktop window, persists data in `%USERPROFILE%\.edupredict\edupredict.db`, and shuts down cleanly on close.

### Standalone Executable & Windows Installer (`dist_app/` & `dist_installer/`)
- Standalone executable: `dist_app\EduPredict\EduPredict.exe`
- Windows installer: `dist_installer\EduPredict-Setup-1.0.0.exe` (compiled with Inno Setup 6.7.3)
- **Code-Signing Note for Windows 11 Smart App Control:** Both `EduPredict.exe` and `EduPredict-Setup-1.0.0.exe` are built **unsigned**. On machines where **Smart App Control** is `On`, Windows blocks unsigned executables/installers until signed with a trusted Authenticode certificate (configure `SignTool=` in `packaging/windows/EduPredict.iss` for public distribution). On systems without Smart App Control blocking unsigned apps, double-clicking `EduPredict-Setup-1.0.0.exe` installs Start Menu / Desktop shortcuts and clean uninstallation.

---

## Option 2 — Developer Setup (Source Mode)

### Prerequisites
- Python 3.14+ (matching `scikit-learn==1.9.1`)
- Node.js 20+ & npm
- Optional: [Tesseract OCR for Windows](https://github.com/UB-Mannheim/tesseract/wiki) for scanned image-only PDFs

### Backend
```powershell
cd C:\Users\adith\EduPredict
pip install -r requirements-desktop.txt
python -m uvicorn backend.main:app --reload
```
API docs: `http://127.0.0.1:8000/docs`

### Frontend
```powershell
cd C:\Users\adith\EduPredict\desktop
npm install
npm run dev
```
Frontend URL: `http://127.0.0.1:5173`

---

## Option 3 — Rebuilding the Windows Installer
Ensure Inno Setup 6 (`ISCC.exe`) and PyInstaller are installed, then run:
```powershell
cd C:\Users\adith\EduPredict
powershell -ExecutionPolicy Bypass -File .\packaging\build_windows.ps1
```
This builds `desktop/dist/`, generates `packaging/windows/edupredict.ico`, bundles `dist_app/EduPredict/EduPredict.exe`, and compiles `dist_installer/EduPredict-Setup-1.0.0.exe` without including `venv/`, `node_modules/`, or test artifacts.
