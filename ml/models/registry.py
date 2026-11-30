"""Central model artifact registry helpers."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.predictor import load_metadata, load_model
from backend.core.config import MODELS_DIR


def get_dropout_model_and_metadata():
    return load_model(), load_metadata()


def load_academic_metadata(models_dir: Path | None = None) -> dict[str, Any]:
    target_dir = models_dir or MODELS_DIR
    path = target_dir / "academic_performance_metadata.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
