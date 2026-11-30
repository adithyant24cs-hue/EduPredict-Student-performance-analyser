"""Held-out test evaluation utilities for EduPredict models."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split

from app.predictor import get_required_features
from ml.explainability.explain import grouped_linear_importance


def compute_dropout_test_evaluation(model, data_path: Path) -> dict[str, Any]:
    """Evaluate the saved sem1 dropout pipeline strictly on the held-out 20% test split."""
    if model is None or not data_path.exists():
        return {}

    df = pd.read_csv(data_path)
    df.columns = df.columns.str.strip().str.replace("Nacionality", "Nationality", regex=False)
    df = df.drop_duplicates().reset_index(drop=True)
    df["Target"] = df["Target"].astype(str).str.strip().str.capitalize()
    df["Dropout_flag"] = (df["Target"] == "Dropout").astype(int)

    cols = get_required_features(model)
    X = df[cols]
    y = df["Dropout_flag"]

    _, X_test, _, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    prob = model.predict_proba(X_test)[:, 1]
    fpr, tpr, _ = roc_curve(y_test, prob)
    prec, rec, _ = precision_recall_curve(y_test, prob)

    thresholds = []
    for th in [0.20, 0.30, 0.40, 0.50, 0.60]:
        pred = (prob >= th).astype(int)
        cm = confusion_matrix(y_test, pred).tolist()
        thresholds.append(
            {
                "threshold": th,
                "accuracy": round(float(accuracy_score(y_test, pred)), 3),
                "precision": round(float(precision_score(y_test, pred, zero_division=0)), 3),
                "recall": round(float(recall_score(y_test, pred, zero_division=0)), 3),
                "f1": round(float(f1_score(y_test, pred, zero_division=0)), 3),
                "flagged_count": int(pred.sum()),
                "confusion_matrix": cm,
            }
        )

    return {
        "n_test_verified": int(len(y_test)),
        "test_dropout_rate": round(float(y_test.mean()), 4),
        "roc_auc": round(float(roc_auc_score(y_test, prob)), 4),
        "average_precision": round(float(average_precision_score(y_test, prob)), 4),
        "roc_curve": {
            "fpr": [round(float(x), 4) for x in fpr[:: max(1, len(fpr) // 35)]],
            "tpr": [round(float(x), 4) for x in tpr[:: max(1, len(tpr) // 35)]],
        },
        "pr_curve": {
            "precision": [round(float(x), 4) for x in prec[:: max(1, len(prec) // 35)]],
            "recall": [round(float(x), 4) for x in rec[:: max(1, len(rec) // 35)]],
        },
        "threshold_comparison": thresholds,
        "logistic_regression_top_features": grouped_linear_importance(model, top_n=10),
    }
