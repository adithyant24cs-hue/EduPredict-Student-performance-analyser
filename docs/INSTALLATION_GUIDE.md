# EduPredict Windows Installation & Troubleshooting Guide

## 1. Windows Desktop Installer (`dist_installer\EduPredict-Setup-1.0.0.exe`)
EduPredict is packaged with **PyInstaller** + **pywebview (Edge WebView2)** + **Inno Setup 6** (`packaging/windows/EduPredict.iss`):
- **Application Name / Publisher:** `EduPredict` (`v1.0.0`)
- **Platform:** Windows 10 / Windows 11 (64-bit)
- **Installer Features:** Installation directory selection (`%LOCALAPPDATA%\Programs\EduPredict` by default, no admin rights needed), Start Menu shortcut, optional Desktop shortcut, installation progress & completion screen, and clean uninstallation via Windows Settings or Start Menu.
- **Data Persistence & Upgrades:** Student records, academic marks, and prediction history are stored in `%USERPROFILE%\.edupredict\edupredict.db`. On startup, `backend/database/migrations.py` automatically creates `edupredict.backup.db` before applying schema updates, so data survives restarts, upgrades, and reinstallation.

### Installing via Setup Executable
1. Download `EduPredict-Setup-1.0.0.exe` from the **Install EduPredict** card on the EduPredict Dashboard (or locate it in `dist_installer\`).
2. Run `EduPredict-Setup-1.0.0.exe`.
3. Choose the installation directory and enable **Create a desktop icon** if desired.
4. Click **Install** and then **Finish** to launch EduPredict.

> **Windows 11 Smart App Control Note:** Unsigned locally generated `.exe` binaries (`dist_app\EduPredict\EduPredict.exe` and `dist_installer\EduPredict-Setup-1.0.0.exe`) are blocked on Windows 11 systems where **Smart App Control** is `On` (`SmartAppControlState = On`) until signed with a trusted Authenticode certificate (configure `SignTool=` in `packaging/windows/EduPredict.iss` for public distribution). On this host, launch the identical desktop window directly via the signed Python runtime:
> ```powershell
> cd C:\Users\adith\EduPredict
> python packaging\desktop_launcher.py
> ```

---

## 2. Dashboard "Install EduPredict" Experience
- **Inside Browser Dev Mode:** Displays Windows 10/11 compatibility, version (`v1.0.0`), an **Install EduPredict** download button (served from `/api/system/installer/download` when `dist_installer\EduPredict-Setup-1.0.0.exe` exists), and an **Installation Guide** modal with requirements and troubleshooting.
- **When Already Installed / Running as Desktop App:** Displays **EduPredict is installed** with the active version number and offers **Open EduPredict** (when opened in a browser) instead of prompting a duplicate installation.

---

## 3. Developer Setup & Rebuilding the Installer
### Development Mode
```powershell
cd C:\Users\adith\EduPredict
python -m uvicorn backend.main:app --reload
# In a second terminal:
cd C:\Users\adith\EduPredict\desktop
npm install
npm run dev
```
### Rebuilding the Windows Installer
```powershell
cd C:\Users\adith\EduPredict
powershell -ExecutionPolicy Bypass -File .\packaging\build_windows.ps1
```

---

## 4. Troubleshooting
| Issue | Cause | Solution |
|---|---|---|
| **Windows Smart App Control blocks `.exe`** | Unsigned development build on a Smart App Control (`On`) PC | Sign `EduPredict.exe` and `EduPredict-Setup-1.0.0.exe` with an Authenticode certificate, or launch via `python packaging\desktop_launcher.py`. |
| **"EduPredict is already running"** | Single-instance lock (`Local\EduPredictDesktopSingleInstance`) | Close the existing EduPredict window before launching a new one. |
| **Backend service error dialog on launch** | Startup timeout or port/DB error | Inspect logs in `%USERPROFILE%\.edupredict\logs\edupredict.log`. |
| **Scanned PDFs report OCR unavailable** | Tesseract OCR not installed | Install [Tesseract OCR for Windows](https://github.com/UB-Mannheim/tesseract/wiki); text-based PDFs work without it. |
