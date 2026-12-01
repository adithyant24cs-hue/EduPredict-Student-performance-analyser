import os
import sys
from pathlib import Path

APP_NAME = "EduPredict"
APP_VERSION = "1.0.0"

# Resolve bundled resources when packaged with PyInstaller, otherwise repo root.
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    RESOURCE_ROOT = Path(sys._MEIPASS)  # type: ignore[attr-defined]
else:
    RESOURCE_ROOT = Path(__file__).resolve().parent.parent.parent

MODELS_DIR = RESOURCE_ROOT / "models"
INSTALLER_DIR = RESOURCE_ROOT / "dist_installer"
TEMPLATES_DIR = RESOURCE_ROOT / "data" / "templates"
MAX_UPLOAD_MB = int(os.getenv("EDUPREDICT_MAX_UPLOAD_MB", "10"))
BULK_MAX_FILE_MB = int(os.getenv("EDUPREDICT_BULK_MAX_FILE_MB", "50"))
BULK_MAX_FILES_PER_UPLOAD = int(os.getenv("EDUPREDICT_BULK_MAX_FILES", "50"))
BULK_MAX_ROWS = int(os.getenv("EDUPREDICT_BULK_MAX_ROWS", "50000"))
BULK_MAX_PDF_PAGES = int(os.getenv("EDUPREDICT_BULK_MAX_PDF_PAGES", "500"))
BULK_CHUNK_SIZE = int(os.getenv("EDUPREDICT_BULK_CHUNK_SIZE", "250"))
LOG_LEVEL = os.getenv("EDUPREDICT_LOG_LEVEL", "INFO").upper()


def is_packaged_desktop() -> bool:
    return bool(
        getattr(sys, "frozen", False)
        or os.getenv("EDUPREDICT_DESKTOP_MODE", "").strip() == "1"
    )


def get_installer_path() -> Path:
    override = os.getenv("EDUPREDICT_INSTALLER_PATH", "").strip()
    if override:
        return Path(override)
    return INSTALLER_DIR / f"EduPredict-Setup-{APP_VERSION}.exe"

DEFAULT_CORS_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:4173",
    "http://localhost:4173",
    "http://tauri.localhost",
    "https://tauri.localhost",
    "tauri://localhost",
]


def get_data_dir() -> Path:
    return Path(os.getenv("EDUPREDICT_DATA_DIR", str(Path.home() / ".edupredict")))


def get_database_path() -> Path:
    return get_data_dir() / "edupredict.db"


def get_uploads_dir() -> Path:
    return get_data_dir() / "uploads"


def get_datasets_dir() -> Path:
    return get_data_dir() / "datasets"


def get_reports_dir() -> Path:
    return get_data_dir() / "reports"


def get_logs_dir() -> Path:
    return get_data_dir() / "logs"


def get_batch_uploads_dir() -> Path:
    return get_data_dir() / "batch_uploads"


# Backward-compatible module constants
DATA_DIR = get_data_dir()
DATABASE_PATH = get_database_path()
UPLOADS_DIR = get_uploads_dir()
DATASETS_DIR = get_datasets_dir()
REPORTS_DIR = get_reports_dir()
LOGS_DIR = get_logs_dir()
BATCH_UPLOADS_DIR = get_batch_uploads_dir()


def get_cors_origins() -> list[str]:
    extra = os.getenv("EDUPREDICT_CORS_ORIGINS", "")
    extras = [item.strip() for item in extra.split(",") if item.strip()]
    return list(dict.fromkeys(DEFAULT_CORS_ORIGINS + extras))


def ensure_data_directory() -> None:
    for directory in (
        get_data_dir(),
        get_uploads_dir(),
        get_datasets_dir(),
        get_reports_dir(),
        get_logs_dir(),
        get_batch_uploads_dir(),
    ):
        directory.mkdir(parents=True, exist_ok=True)
