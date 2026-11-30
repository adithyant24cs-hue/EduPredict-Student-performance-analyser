from pathlib import Path
import os

APP_NAME = "EduPredict"
APP_VERSION = "1.0.0"

# Use an application-data directory in production.
DATA_DIR = Path(
    os.getenv("EDUPREDICT_DATA_DIR", str(Path.home() / ".edupredict"))
)

DATABASE_PATH = DATA_DIR / "edupredict.db"

def ensure_data_directory():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
