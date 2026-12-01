import json
import shutil
import sqlite3
from pathlib import Path

from backend.core.config import MODELS_DIR, get_database_path
from backend.database.connection import get_connection

COLUMN_MIGRATIONS: dict[str, list[tuple[str, str]]] = {
    "academic_records": [
        ("max_marks", "REAL"),
    ],
    "predictions": [
        ("prediction_type", "TEXT DEFAULT 'dropout'"),
        ("details_json", "TEXT"),
        ("batch_item_id", "INTEGER"),
    ],
    "recommendations": [
        ("priority", "TEXT"),
        ("reason", "TEXT"),
    ],
    "uploaded_documents": [
        ("file_size", "INTEGER"),
        ("mime_type", "TEXT"),
        ("extraction_method", "TEXT"),
        ("records_extracted", "INTEGER DEFAULT 0"),
        ("summary_json", "TEXT"),
    ],
    "reports": [
        ("report_type", "TEXT DEFAULT 'student'"),
        ("title", "TEXT"),
        ("format", "TEXT DEFAULT 'pdf'"),
    ],
    "notifications": [
        ("category", "TEXT DEFAULT 'system'"),
        ("severity", "TEXT DEFAULT 'info'"),
        ("source_key", "TEXT"),
    ],
}

DEFAULT_SETTINGS: dict[str, str] = {
    "theme": "dark",
    "pass_percentage": "40",
    "weak_threshold": "50",
    "good_threshold": "75",
    "required_attendance": "75",
    "gpa_scale": "10",
    "study_hours": "15",
    "alert_threshold": "0.40",
    "notify_high_risk": "true",
    "notify_registrations": "true",
    "notify_imports": "true",
    "llm_enabled": "false",
    "llm_provider": "none",
}


def _existing_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return {row["name"] for row in rows}


def _seed_defaults(connection: sqlite3.Connection) -> None:
    for key, value in DEFAULT_SETTINGS.items():
        connection.execute(
            """
            INSERT OR IGNORE INTO app_settings (setting_key, setting_value)
            VALUES (?, ?)
            """,
            (key, value),
        )

    existing_model = connection.execute(
        "SELECT id FROM model_versions WHERE version = ?",
        ("sem1-logistic-regression",),
    ).fetchone()
    if existing_model is None:
        meta_path = MODELS_DIR / "model_metadata.json"
        meta_json = "{}"
        if meta_path.exists():
            meta_json = meta_path.read_text(encoding="utf-8")
        try:
            parsed = json.loads(meta_json)
            model_name = parsed.get("model_name", "Logistic Regression")
        except json.JSONDecodeError:
            model_name = "Logistic Regression"

        connection.execute(
            """
            INSERT INTO model_versions (model_name, version, metadata_json)
            VALUES (?, ?, ?)
            """,
            (model_name, "sem1-logistic-regression", meta_json),
        )


def _backup_existing_database() -> None:
    """Create a safe backup before applying schema migrations to an existing DB."""
    db_path = get_database_path()
    if db_path.exists() and db_path.stat().st_size > 0:
        backup_path = db_path.with_name("edupredict.backup.db")
        try:
            shutil.copy2(db_path, backup_path)
        except OSError:
            pass


def run_migrations() -> None:
    """Apply idempotent schema creation, column additions, and default seeds."""
    _backup_existing_database()
    schema_path = Path(__file__).with_name("schema.sql")
    schema = schema_path.read_text(encoding="utf-8")

    with get_connection() as connection:
        connection.executescript(schema)

        for table, columns in COLUMN_MIGRATIONS.items():
            existing = _existing_columns(connection, table)
            for column_name, column_def in columns:
                if column_name not in existing:
                    connection.execute(
                        f"ALTER TABLE {table} ADD COLUMN {column_name} {column_def}"
                    )

        _seed_defaults(connection)
        connection.commit()
