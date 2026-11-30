"""
EduPredict Windows Desktop Launcher.

Starts the local FastAPI backend on an available 127.0.0.1 port,
enforces a single desktop instance, waits for /api/health, opens a
native Edge WebView2 window, and shuts down the backend cleanly on exit.
"""
from __future__ import annotations

import ctypes
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


def _ensure_stdio_for_windowed_pyinstaller() -> None:
    """Redirect None stdout/stderr in PyInstaller --noconsole builds so Uvicorn never crashes."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _show_message_dialog(title: str, message: str, icon: int = 0x10) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, message, title, icon)
    except Exception:
        print(f"{title}: {message}", file=sys.stderr)


def _acquire_single_instance_mutex():
    """Prevent multiple EduPredict desktop backend processes from running simultaneously."""
    if sys.platform != "win32":
        return None, True
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\EduPredictDesktopSingleInstance")
        last_error = kernel32.GetLastError()
        if handle and last_error == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return None, False
        return handle, True
    except Exception:
        return None, True


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_health(port: int, timeout_seconds: float = 25.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    url = f"http://127.0.0.1:{port}/api/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.25)
    return False


def main() -> int:
    _ensure_stdio_for_windowed_pyinstaller()
    os.environ["EDUPREDICT_DESKTOP_MODE"] = "1"

    mutex_handle, acquired = _acquire_single_instance_mutex()
    if not acquired:
        _show_message_dialog(
            "EduPredict Already Running",
            "EduPredict Desktop is already open on this computer.",
            icon=0x40,
        )
        return 0

    # Allow running directly from source tree as well as frozen bundle.
    if not getattr(sys, "frozen", False):
        repo_root = Path(__file__).resolve().parent.parent
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))

    try:
        import uvicorn
        import webview
        from backend.core.config import APP_NAME, APP_VERSION, get_logs_dir
        from backend.main import app as fastapi_app
    except Exception as exc:
        _show_message_dialog(
            "EduPredict Startup Error",
            f"Unable to initialize EduPredict components ({type(exc).__name__}): {exc}",
        )
        if mutex_handle:
            ctypes.windll.kernel32.CloseHandle(mutex_handle)
        return 1

    port = _find_free_port()
    config = uvicorn.Config(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
    )
    server = uvicorn.Server(config)

    server_thread = threading.Thread(
        target=server.run,
        name="edupredict-uvicorn",
        daemon=True,
    )
    server_thread.start()

    if not _wait_for_health(port):
        server.should_exit = True
        _show_message_dialog(
            f"{APP_NAME} Service Error",
            (
                f"{APP_NAME} local backend did not respond in time on 127.0.0.1:{port}.\n\n"
                f"Check diagnostic logs at: {get_logs_dir()}"
            ),
        )
        if mutex_handle:
            ctypes.windll.kernel32.CloseHandle(mutex_handle)
        return 1

    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.create_window(
            title=f"{APP_NAME} v{APP_VERSION} — Student Performance & Dropout Analytics",
            url=f"http://127.0.0.1:{port}/",
            width=1360,
            height=860,
            min_size=(1024, 680),
        )
        webview.start(gui="edgechromium")
    except Exception as exc:
        _show_message_dialog(
            f"{APP_NAME} Window Error",
            f"Could not launch desktop window ({type(exc).__name__}): {exc}",
        )
        server.should_exit = True
        server_thread.join(timeout=5)
        if mutex_handle:
            ctypes.windll.kernel32.CloseHandle(mutex_handle)
        return 1

    server.should_exit = True
    server_thread.join(timeout=5)
    if mutex_handle:
        ctypes.windll.kernel32.CloseHandle(mutex_handle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
