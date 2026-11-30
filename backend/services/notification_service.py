import logging
from typing import Optional

from backend.database.connection import get_connection

logger = logging.getLogger("edupredict")


def _setting_enabled(connection, key: str, default: bool = True) -> bool:
    row = connection.execute(
        "SELECT setting_value FROM app_settings WHERE setting_key = ?",
        (key,),
    ).fetchone()
    if row is None or row["setting_value"] is None:
        return default
    return str(row["setting_value"]).strip().lower() in ("1", "true", "yes", "on")


def create_notification(
    title: str,
    message: str,
    category: str = "system",
    severity: str = "info",
    source_key: Optional[str] = None,
    setting_key: Optional[str] = None,
) -> Optional[int]:
    """
    Persist a notification in SQLite if enabled in settings and not duplicated by source_key.
    Returns the created notification id, or None if skipped.
    """
    try:
        with get_connection() as connection:
            if setting_key and not _setting_enabled(connection, setting_key, True):
                return None

            if source_key:
                existing = connection.execute(
                    "SELECT id FROM notifications WHERE source_key = ?",
                    (source_key,),
                ).fetchone()
                if existing is not None:
                    return None

            cursor = connection.execute(
                """
                INSERT INTO notifications (title, message, category, severity, source_key, is_read)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (title, message, category, severity, source_key),
            )
            return cursor.lastrowid
    except Exception as exc:
        logger.warning("Failed to record notification (%s): %s", category, type(exc).__name__)
        return None
