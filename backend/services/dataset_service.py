import io
import json
import math
import re
import uuid
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.model_selection import train_test_split

from app.predictor import load_metadata
from backend.core.config import RESOURCE_ROOT, ensure_data_directory, get_datasets_dir
from backend.database.connection import get_connection
from backend.services.notification_service import create_notification

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_DATASET_MB = 25

BUILTIN_DATASETS = [
    {
        "name": "UCI Dropout & Academic Success (sem1 cleaned)",
        "rel_path": "data/processed/dropout_clean.csv",
        "source": "built-in",
        "description": "UCI Dataset 697 cleaned dataset (4,424 students, 37 columns). Powers the sem1 Logistic Regression dropout model.",
        "target_column": "Target",
        "dataset_version": "1.0-uci697",
        "associated_model": "sem1-logistic-regression",
    },
    {
        "name": "UCI Student Performance — Mathematics",
        "rel_path": "data/processed/student_math_clean.csv",
        "source": "built-in",
        "description": "UCI Student Performance Math cohort (395 students, G1/G2/G3 grades). Separate schema from dropout dataset.",
        "target_column": "G3",
        "dataset_version": "1.0-uci-math",
        "associated_model": "academic-performance-g3",
    },
    {
        "name": "UCI Student Performance — Portuguese",
        "rel_path": "data/processed/student_por_clean.csv",
        "source": "built-in",
        "description": "UCI Student Performance Portuguese cohort (649 students, G1/G2/G3 grades). Shares 382 students with Math.",
        "target_column": "G3",
        "dataset_version": "1.0-uci-por",
        "associated_model": "academic-performance-g3",
    },
]


def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and (math.isnan(value) or not math.isfinite(value)):
        return None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _read_tabular_file(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
            header = handle.readline()
        sep = ";" if header.count(";") > header.count(",") else ","
        df = pd.read_csv(path, sep=sep)
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    else:
        raise ValueError("Unsupported file format. Upload .csv, .xlsx, or .xls.")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _detect_schema_compatibility(columns: list[str]) -> str:
    col_set = set(columns)
    meta = load_metadata()
    sem1_features = set(meta.get("features", []))
    if sem1_features and sem1_features.issubset(col_set):
        return "dropout_sem1_compatible"
    if {"G1", "G2", "G3", "studytime", "failures"}.issubset(col_set):
        return "uci_student_performance_g3"
    return "custom"


def _profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    columns_info = []
    for col in df.columns:
        series = df[col]
        missing = int(series.isna().sum())
        if pd.api.types.is_bool_dtype(series):
            dtype = "boolean"
        elif pd.api.types.is_numeric_dtype(series):
            dtype = "integer" if pd.api.types.is_integer_dtype(series) else "numeric"
        else:
            dtype = "categorical/text"
        columns_info.append(
            {
                "name": str(col),
                "dtype": dtype,
                "non_null": int(len(series) - missing),
                "missing": missing,
                "missing_pct": round((missing / len(df) * 100), 2) if len(df) else 0.0,
                "unique": int(series.nunique(dropna=True)),
            }
        )

    dup_count = int(df.duplicated().sum())
    total_missing = int(df.isna().sum().sum())
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "duplicate_rows": dup_count,
        "total_missing_cells": total_missing,
        "schema_compatibility": _detect_schema_compatibility(list(df.columns)),
        "columns": columns_info,
    }


def ensure_builtin_datasets() -> None:
    with get_connection() as connection:
        for item in BUILTIN_DATASETS:
            full_path = (RESOURCE_ROOT / item["rel_path"]).resolve()
            if not full_path.exists():
                continue
            existing = connection.execute(
                "SELECT id FROM datasets WHERE file_path = ? AND source = 'built-in'",
                (str(full_path),),
            ).fetchone()
            if existing is not None:
                continue
            try:
                df = _read_tabular_file(full_path)
                profile = _profile_dataframe(df)
                connection.execute(
                    """
                    INSERT INTO datasets
                        (name, source, description, target_column, feature_columns_json,
                         dataset_version, file_path, row_count, column_count, schema_json, associated_model)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["name"],
                        item["source"],
                        item["description"],
                        item["target_column"],
                        json.dumps([c for c in df.columns if c != item["target_column"]]),
                        item["dataset_version"],
                        str(full_path),
                        profile["row_count"],
                        profile["column_count"],
                        json.dumps(profile),
                        item["associated_model"],
                    ),
                )
            except Exception:
                continue


def list_datasets() -> list[dict[str, Any]]:
    ensure_builtin_datasets()
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, name, source, description, target_column, feature_columns_json,
                   dataset_version, row_count, column_count, schema_json, associated_model, created_at
            FROM datasets
            ORDER BY CASE WHEN source = 'built-in' THEN 0 ELSE 1 END, id DESC
            """
        ).fetchall()

    items = []
    for row in rows:
        d = dict(row)
        schema = json.loads(d.pop("schema_json") or "{}")
        d["feature_columns"] = json.loads(d.pop("feature_columns_json") or "[]")
        d["schema_compatibility"] = schema.get("schema_compatibility", "custom")
        d["duplicate_rows"] = schema.get("duplicate_rows", 0)
        d["total_missing_cells"] = schema.get("total_missing_cells", 0)
        items.append(d)
    return items


def _get_dataset_row(dataset_id: int) -> dict[str, Any] | None:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
    return dict(row) if row else None


def upload_dataset(
    file_bytes: bytes,
    filename: str,
    name: str | None = None,
    description: str | None = None,
    source: str = "uploaded",
    target_column: str | None = None,
) -> dict[str, Any]:
    ensure_data_directory()
    base = SAFE_NAME_RE.sub("_", Path(filename or "dataset.csv").name).strip("._") or "dataset.csv"
    suffix = Path(base).suffix.lower()
    if suffix not in (".csv", ".xlsx", ".xls"):
        raise ValueError("Only .csv, .xlsx, and .xls dataset files are supported.")
    if len(file_bytes) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(file_bytes) > MAX_DATASET_MB * 1024 * 1024:
        raise ValueError(f"Dataset exceeds the {MAX_DATASET_MB} MB limit.")

    datasets_dir = get_datasets_dir().resolve()
    stored_path = (datasets_dir / f"{uuid.uuid4().hex[:10]}_{base}").resolve()
    if stored_path.parent != datasets_dir:
        raise ValueError("Invalid dataset file path.")

    stored_path.write_bytes(file_bytes)
    try:
        df = _read_tabular_file(stored_path)
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        raise ValueError(f"Could not parse dataset: {exc}") from exc

    if df.empty or len(df.columns) == 0:
        stored_path.unlink(missing_ok=True)
        raise ValueError("Dataset contains no rows or columns.")

    profile = _profile_dataframe(df)
    selected_target = target_column.strip() if target_column and target_column.strip() in df.columns else None
    feature_cols = [c for c in df.columns if c != selected_target]
    dataset_name = (name or Path(base).stem).strip()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO datasets
                (name, source, description, target_column, feature_columns_json,
                 dataset_version, file_path, row_count, column_count, schema_json, associated_model)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dataset_name,
                source,
                (description or "").strip() or None,
                selected_target,
                json.dumps(feature_cols),
                "1.0",
                str(stored_path),
                profile["row_count"],
                profile["column_count"],
                json.dumps(profile),
                "sem1-logistic-regression" if profile["schema_compatibility"] == "dropout_sem1_compatible" else None,
            ),
        )
        new_id = cursor.lastrowid

    create_notification(
        title="Dataset registered",
        message=f"Dataset '{dataset_name}' uploaded ({profile['row_count']} rows, {profile['column_count']} columns).",
        category="dataset",
        severity="info",
        source_key=f"dataset_{new_id}",
        setting_key="notify_imports",
    )

    return {"id": new_id, "name": dataset_name, "profile": profile}


def get_dataset_preview(dataset_id: int, limit: int = 25, offset: int = 0) -> dict[str, Any]:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    df = _read_tabular_file(Path(row["file_path"]))
    sliced = df.iloc[offset : offset + limit]
    records = _json_safe(sliced.astype(object).where(pd.notna(sliced), None).to_dict(orient="records"))
    return {
        "id": dataset_id,
        "name": row["name"],
        "columns": list(df.columns),
        "total_rows": int(len(df)),
        "rows": records,
    }


def get_dataset_profile(dataset_id: int) -> dict[str, Any]:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    df = _read_tabular_file(Path(row["file_path"]))
    profile = _profile_dataframe(df)
    target = row["target_column"]
    target_summary = None
    if target and target in df.columns:
        s = df[target]
        if pd.api.types.is_numeric_dtype(s) and s.nunique() > 12:
            target_summary = {
                "kind": "regression",
                "min": float(s.min()),
                "max": float(s.max()),
                "mean": round(float(s.mean()), 3),
                "std": round(float(s.std()), 3),
            }
        else:
            counts = {str(k): int(v) for k, v in s.value_counts(dropna=False).head(12).items()}
            target_summary = {"kind": "classification", "class_counts": counts}

    return {
        "id": dataset_id,
        "name": row["name"],
        "source": row["source"],
        "description": row["description"],
        "dataset_version": row["dataset_version"],
        "target_column": target,
        "associated_model": row["associated_model"],
        "profile": profile,
        "target_summary": target_summary,
    }


def update_dataset_config(
    dataset_id: int,
    target_column: str | None,
    description: str | None,
    dataset_version: str | None,
) -> dict[str, Any]:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    df = _read_tabular_file(Path(row["file_path"]))
    cleaned_target = target_column.strip() if target_column else None
    if cleaned_target and cleaned_target not in df.columns:
        raise ValueError(f"Column '{cleaned_target}' does not exist in this dataset.")
    feature_cols = [c for c in df.columns if c != cleaned_target]

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE datasets
            SET target_column = ?, feature_columns_json = ?,
                description = COALESCE(?, description),
                dataset_version = COALESCE(?, dataset_version)
            WHERE id = ?
            """,
            (
                cleaned_target,
                json.dumps(feature_cols),
                description.strip() if description is not None else None,
                dataset_version.strip() if dataset_version is not None else None,
                dataset_id,
            ),
        )
    return get_dataset_profile(dataset_id)


def clean_preview(
    dataset_id: int,
    drop_duplicates: bool = True,
    drop_missing_rows: bool = False,
) -> dict[str, Any]:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    df = _read_tabular_file(Path(row["file_path"]))
    orig_rows = len(df)
    work = df.copy()
    dups_removed = 0
    if drop_duplicates:
        before = len(work)
        work = work.drop_duplicates()
        dups_removed = before - len(work)
    missing_removed = 0
    if drop_missing_rows:
        before = len(work)
        work = work.dropna()
        missing_removed = before - len(work)
    return {
        "original_rows": orig_rows,
        "resulting_rows": len(work),
        "duplicates_removed": dups_removed,
        "missing_rows_removed": missing_removed,
        "remaining_missing_cells": int(work.isna().sum().sum()),
    }


def split_preview(
    dataset_id: int,
    test_size: float = 0.2,
    random_state: int = 42,
    stratify: bool = True,
) -> dict[str, Any]:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    df = _read_tabular_file(Path(row["file_path"]))
    target = row["target_column"]
    strat_col = None
    stratified_used = False
    if stratify and target and target in df.columns:
        vc = df[target].value_counts()
        if len(vc) >= 2 and int(vc.min()) >= 2 and len(vc) <= 20:
            strat_col = df[target]
            stratified_used = True

    train_idx, test_idx = train_test_split(
        df.index,
        test_size=test_size,
        random_state=random_state,
        stratify=strat_col,
    )
    train_dist = None
    test_dist = None
    if stratified_used and target:
        train_dist = {str(k): int(v) for k, v in df.loc[train_idx, target].value_counts().items()}
        test_dist = {str(k): int(v) for k, v in df.loc[test_idx, target].value_counts().items()}

    return {
        "total_rows": len(df),
        "train_rows": len(train_idx),
        "test_rows": len(test_idx),
        "test_size": test_size,
        "random_state": random_state,
        "stratified": stratified_used,
        "target_column": target,
        "train_distribution": train_dist,
        "test_distribution": test_dist,
    }


def export_dataset_csv(dataset_id: int) -> tuple[str, str]:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    df = _read_tabular_file(Path(row["file_path"]))
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    safe_name = SAFE_NAME_RE.sub("_", row["name"]).strip("_") or f"dataset_{dataset_id}"
    return f"{safe_name}.csv", buf.getvalue()


def delete_dataset(dataset_id: int) -> None:
    row = _get_dataset_row(dataset_id)
    if row is None:
        raise KeyError("Dataset not found.")
    if row["source"] == "built-in":
        raise PermissionError("Built-in benchmark datasets cannot be deleted.")
    path = Path(row["file_path"])
    datasets_dir = get_datasets_dir().resolve()
    try:
        resolved = path.resolve()
        if resolved.parent == datasets_dir and resolved.exists():
            resolved.unlink()
    except Exception:
        pass
    with get_connection() as connection:
        connection.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
