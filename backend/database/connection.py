import sqlite3

from backend.core.config import ensure_data_directory, get_database_path


class ClosingConnection(sqlite3.Connection):
    """SQLite connection that commits/rolls back and closes on context exit."""

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            return super().__exit__(exc_type, exc_val, exc_tb)
        finally:
            self.close()


def get_connection() -> sqlite3.Connection:
    ensure_data_directory()

    connection = sqlite3.connect(get_database_path(), factory=ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection
