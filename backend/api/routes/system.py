import subprocess
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.core.config import (
    APP_NAME,
    APP_VERSION,
    get_installer_path,
    is_packaged_desktop,
)

router = APIRouter(tags=["System"])

APP_UNINSTALL_ID = "{8F6A1D3B-4A72-4E8B-A1D2-9C7A82E1F001}_is1"


def _query_windows_installation() -> dict[str, Any]:
    """Inspect Windows Uninstall registry for an existing EduPredict installation."""
    if sys.platform != "win32":
        return {"installed": False, "installed_version": None, "exe_exists": False, "_exe_path": None}

    try:
        import winreg
    except ImportError:
        return {"installed": False, "installed_version": None, "exe_exists": False, "_exe_path": None}

    roots = [winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE]
    subkey = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_UNINSTALL_ID}"

    for root in roots:
        try:
            with winreg.OpenKey(root, subkey) as key:
                install_loc, _ = winreg.QueryValueEx(key, "InstallLocation")
                try:
                    version, _ = winreg.QueryValueEx(key, "DisplayVersion")
                except OSError:
                    version = APP_VERSION
                exe_path = Path(str(install_loc)) / "EduPredict.exe"
                return {
                    "installed": True,
                    "installed_version": str(version),
                    "exe_exists": exe_path.exists(),
                    "_exe_path": str(exe_path) if exe_path.exists() else None,
                }
        except OSError:
            continue

    return {"installed": False, "installed_version": None, "exe_exists": False, "_exe_path": None}


@router.get("/system/install-status")
def get_install_status():
    """Return desktop runtime status, Windows installation status, and installer availability."""
    running_desktop = is_packaged_desktop()
    reg_info = _query_windows_installation()
    installer_path = get_installer_path()
    installer_available = installer_path.exists() and installer_path.is_file()

    # If running as the packaged executable, EduPredict is effectively running in desktop mode.
    is_installed = bool(reg_info["installed"] or getattr(sys, "frozen", False))

    return {
        "application": APP_NAME,
        "publisher": APP_NAME,
        "version": APP_VERSION,
        "platform": "Windows 10 / 11 (64-bit)",
        "running_in_desktop": running_desktop,
        "is_installed": is_installed,
        "installed_version": reg_info["installed_version"] or (APP_VERSION if is_installed else None),
        "can_launch_installed": bool(reg_info["exe_exists"] and not running_desktop),
        "installer_available": installer_available,
        "installer_filename": installer_path.name if installer_available else None,
        "installer_size_mb": (
            round(installer_path.stat().st_size / (1024 * 1024), 1)
            if installer_available
            else None
        ),
        "data_persistence": "Local SQLite database preserved across restarts and upgrades",
        "system_requirements": [
            "Windows 10 or Windows 11 (64-bit)",
            "Microsoft Edge WebView2 Runtime (pre-installed on Windows 11)",
            "Approx. 450 MB free disk space",
            "No external internet connection required after installation",
        ],
    }


@router.api_route("/system/installer/download", methods=["GET", "HEAD"])
def download_windows_installer():
    """Serve the verified Windows installer executable if built on disk."""
    installer_path = get_installer_path()
    if not installer_path.exists() or not installer_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Windows installer has not been generated yet. Run packaging/build_windows.ps1 first.",
        )

    return FileResponse(
        path=installer_path,
        media_type="application/octet-stream",
        filename=installer_path.name,
    )


@router.post("/system/launch-desktop")
def launch_installed_desktop():
    """Launch the installed EduPredict.exe from a browser session when installed."""
    if is_packaged_desktop():
        return {"ok": True, "already_running": True, "message": "EduPredict Desktop is already open."}

    reg_info = _query_windows_installation()
    exe_path = reg_info.get("_exe_path")
    if not exe_path:
        raise HTTPException(
            status_code=404,
            detail="Installed EduPredict.exe was not found on this PC.",
        )

    try:
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([exe_path], creationflags=flags)
        return {"ok": True, "message": "EduPredict Desktop launch requested."}
    except OSError as exc:
        raise HTTPException(
            status_code=403,
            detail=f"Windows blocked or could not start the installed application ({type(exc).__name__}).",
        ) from exc
