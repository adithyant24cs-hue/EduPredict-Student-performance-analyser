from fastapi import APIRouter

from backend.core.config import APP_NAME, APP_VERSION
from backend.database.connection import get_connection

router = APIRouter(tags=["System"])


@router.get("/health")
def health_check():
    db_ok = True
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
    except Exception:
        db_ok = False

    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
    }
