import sqlite3

from backend.core.config import DATABASE_PATH, ensure_data_directory


def get_connection():
    ensure_data_directory()

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection
