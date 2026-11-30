"""Model explainability helpers for global and per-student feature drivers."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.predictor import get_required_features, get_top_features, student_factors


def grouped_linear_importance(model, top_n: int = 10) -> dict[str, float]:
    """Compute grouped absolute coefficient magnitudes across original input features."""
    if model is None:
        return {}
    try:
        cols = get_required_features(model)
        clf = model.steps[-1][1]
        prep = model[:-1]
        names = prep.get_feature_names_out()
        coefs = np.abs(clf.coef_[0])
        importance: dict[str, float] = {}
        for raw_name, val in zip(names, coefs):
            clean = str(raw_name)
            for prefix in ("num__", "bin__", "cat__", "remainder__"):
                clean = clean.replace(prefix, "")
            base = next(
                (c for c in sorted(cols, key=len, reverse=True) if clean == c or clean.startswith(c + "_")),
                clean,
            )
            importance[base] = importance.get(base, 0.0) + float(val)
        return {
            k: round(v, 3)
            for k, v in sorted(importance.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
        }
    except Exception:
        return {}


__all__ = ["grouped_linear_importance", "student_factors", "get_top_features"]
