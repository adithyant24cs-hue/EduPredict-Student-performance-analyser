"""
Reproducible training and evaluation script for EduPredict Academic Performance Prediction
using the UCI Student Performance datasets (Mathematics and Portuguese).

Strictly isolated from the UCI 697 Dropout dataset schema.
Evaluates both:
  1. G3 Final Grade Regression (Ridge, RandomForestRegressor, HistGradientBoostingRegressor)
  2. Pass/At-Risk Classification (G3 >= 10 vs G3 < 10)
across two feature sets:
  - early (excludes G1, G2 — true early-warning before period grades)
  - midterm (includes G1, G2 — mid-term grade forecasting)
"""
from __future__ import annotations

import json
import math
import platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    roc_curve,
    root_mean_squared_error,
)
from sklearn.model_selection import StratifiedKFold, KFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
MODELS_DIR.mkdir(exist_ok=True)

PASS_GRADE = 10  # Standard Portuguese 0-20 passing threshold documented in Cortez & Silva (2008)

BASE_FEATURES = [
    "school", "sex", "age", "address", "famsize", "Pstatus",
    "Medu", "Fedu", "Mjob", "Fjob", "reason", "guardian",
    "traveltime", "studytime", "failures", "schoolsup", "famsup",
    "paid", "activities", "nursery", "higher", "internet", "romantic",
    "famrel", "freetime", "goout", "Dalc", "Walc", "health", "absences",
]
MIDTERM_FEATURES = BASE_FEATURES + ["G1", "G2"]

FEATURE_DESCRIPTIONS = {
    "school": "Student's school (GP = Gabriel Pereira, MS = Mousinho da Silveira)",
    "sex": "Student's sex (F = Female, M = Male)",
    "age": "Student's age (15 to 22)",
    "address": "Home address type (U = Urban, R = Rural)",
    "famsize": "Family size (LE3 = <=3, GT3 = >3)",
    "Pstatus": "Parent cohabitation status (T = Together, A = Apart)",
    "Medu": "Mother's education (0=none, 1=4th, 2=5th-9th, 3=secondary, 4=higher)",
    "Fedu": "Father's education (0=none, 1=4th, 2=5th-9th, 3=secondary, 4=higher)",
    "Mjob": "Mother's job",
    "Fjob": "Father's job",
    "reason": "Reason to choose school",
    "guardian": "Student's guardian",
    "traveltime": "Home to school travel time (1=<15m .. 4=>1h)",
    "studytime": "Weekly study time (1=<2h, 2=2-5h, 3=5-10h, 4=>10h)",
    "failures": "Number of past class failures (0-4)",
    "schoolsup": "Extra educational school support (yes/no)",
    "famsup": "Family educational support (yes/no)",
    "paid": "Extra paid classes within course subject (yes/no)",
    "activities": "Extra-curricular activities (yes/no)",
    "nursery": "Attended nursery school (yes/no)",
    "higher": "Wants to take higher education (yes/no)",
    "internet": "Internet access at home (yes/no)",
    "romantic": "With a romantic relationship (yes/no)",
    "famrel": "Family relationship quality (1=very bad .. 5=excellent)",
    "freetime": "Free time after school (1=very low .. 5=very high)",
    "goout": "Going out with friends (1=very low .. 5=very high)",
    "Dalc": "Workday alcohol consumption (1=very low .. 5=very high)",
    "Walc": "Weekend alcohol consumption (1=very low .. 5=very high)",
    "health": "Current health status (1=very bad .. 5=very good)",
    "absences": "Number of school absences (0 to 93)",
    "G1": "First period grade (0 to 20)",
    "G2": "Second period grade (0 to 20)",
}


def build_preprocessor(df: pd.DataFrame, feature_cols: list[str]) -> ColumnTransformer:
    cat_cols = [c for c in feature_cols if df[c].dtype == "object" or str(df[c].dtype) == "str"]
    num_cols = [c for c in feature_cols if c not in cat_cols]
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def _group_feature_importance(names, values, feature_cols) -> dict[str, float]:
    grouped: dict[str, float] = {}
    for raw_name, val in zip(names, values):
        base = next((c for c in sorted(feature_cols, key=len, reverse=True) if raw_name == c or raw_name.startswith(c + "_")), raw_name)
        grouped[base] = grouped.get(base, 0.0) + float(abs(val))
    ordered = sorted(grouped.items(), key=lambda kv: kv[1], reverse=True)
    return {k: round(v, 4) for k, v in ordered[:12]}


def train_subject_track(subject_key: str, csv_path: Path) -> dict:
    df = pd.read_csv(csv_path)
    df = df.drop_duplicates().reset_index(drop=True)

    y_reg = df["G3"].astype(float)
    # Target for classification: 1 = At Risk (G3 < 10), 0 = Pass (G3 >= 10)
    y_cls = (y_reg < PASS_GRADE).astype(int)

    indices = df.index
    train_idx, test_idx = train_test_split(
        indices, test_size=0.2, random_state=42, stratify=y_cls
    )

    track_summary: dict = {
        "subject": subject_key,
        "dataset_file": csv_path.name,
        "total_rows": int(len(df)),
        "n_train": int(len(train_idx)),
        "n_test": int(len(test_idx)),
        "pass_threshold_g3": PASS_GRADE,
        "at_risk_rate_train": round(float(y_cls.loc[train_idx].mean()), 4),
        "g3_mean_train": round(float(y_reg.loc[train_idx].mean()), 3),
        "feature_sets": {},
    }

    for fs_name, cols in [("early", BASE_FEATURES), ("midterm", MIDTERM_FEATURES)]:
        X_train = df.loc[train_idx, cols]
        X_test = df.loc[test_idx, cols]
        yr_train, yr_test = y_reg.loc[train_idx], y_reg.loc[test_idx]
        yc_train, yc_test = y_cls.loc[train_idx], y_cls.loc[test_idx]

        # ---- Regression candidates ----
        reg_models = {
            "Ridge Regression": Ridge(alpha=10.0),
            "Random Forest Regressor": RandomForestRegressor(
                n_estimators=250, min_samples_leaf=3, random_state=42, n_jobs=-1
            ),
            "Gradient Boosting Regressor": GradientBoostingRegressor(
                n_estimators=150, max_depth=3, random_state=42
            ),
        }
        reg_comparison = []
        best_reg_name, best_reg_pipe, best_rmse = None, None, float("inf")
        cv_kf = KFold(n_splits=5, shuffle=True, random_state=42)

        for name, estimator in reg_models.items():
            pipe = Pipeline([("prep", build_preprocessor(df, cols)), ("reg", estimator)])
            cv_neg_rmse = cross_val_score(
                pipe, X_train, yr_train, cv=cv_kf, scoring="neg_root_mean_squared_error"
            )
            pipe.fit(X_train, yr_train)
            preds = np.clip(pipe.predict(X_test), 0.0, 20.0)
            mae = float(mean_absolute_error(yr_test, preds))
            rmse = float(root_mean_squared_error(yr_test, preds))
            r2 = float(r2_score(yr_test, preds))
            reg_comparison.append(
                {
                    "model": name,
                    "cv_rmse": round(float(-cv_neg_rmse.mean()), 3),
                    "test_mae": round(mae, 3),
                    "test_rmse": round(rmse, 3),
                    "test_r2": round(r2, 3),
                }
            )
            if rmse < best_rmse:
                best_rmse = rmse
                best_reg_name = name
                best_reg_pipe = pipe

        # ---- Classification candidates (At-Risk: G3 < 10) ----
        cls_models = {
            "Logistic Regression": LogisticRegression(
                max_iter=2000, class_weight="balanced", random_state=42
            ),
            "Random Forest Classifier": RandomForestClassifier(
                n_estimators=250, min_samples_leaf=3, class_weight="balanced_subsample",
                random_state=42, n_jobs=-1
            ),
            "Gradient Boosting Classifier": GradientBoostingClassifier(
                n_estimators=150, max_depth=3, random_state=42
            ),
        }
        cls_comparison = []
        best_cls_name, best_cls_pipe, best_auc = None, None, -1.0
        cv_skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

        for name, estimator in cls_models.items():
            pipe = Pipeline([("prep", build_preprocessor(df, cols)), ("clf", estimator)])
            cv_auc = cross_val_score(
                pipe, X_train, yc_train, cv=cv_skf, scoring="roc_auc"
            )
            pipe.fit(X_train, yc_train)
            prob = pipe.predict_proba(X_test)[:, 1]
            pred = (prob >= 0.5).astype(int)
            auc = float(roc_auc_score(yc_test, prob))
            cls_comparison.append(
                {
                    "model": name,
                    "cv_roc_auc": round(float(cv_auc.mean()), 3),
                    "accuracy": round(float(accuracy_score(yc_test, pred)), 3),
                    "precision": round(float(precision_score(yc_test, pred, zero_division=0)), 3),
                    "recall": round(float(recall_score(yc_test, pred, zero_division=0)), 3),
                    "f1": round(float(f1_score(yc_test, pred, zero_division=0)), 3),
                    "roc_auc": round(auc, 3),
                }
            )
            if auc > best_auc:
                best_auc = auc
                best_cls_name = name
                best_cls_pipe = pipe

        # Save best pipelines
        reg_file = f"academic_perf_{subject_key}_{fs_name}_reg.joblib"
        cls_file = f"academic_perf_{subject_key}_{fs_name}_cls.joblib"
        joblib.dump(best_reg_pipe, MODELS_DIR / reg_file, compress=3)
        joblib.dump(best_cls_pipe, MODELS_DIR / cls_file, compress=3)

        # Evaluation details for best classifier
        best_prob = best_cls_pipe.predict_proba(X_test)[:, 1]
        best_pred = (best_prob >= 0.5).astype(int)
        cm = confusion_matrix(yc_test, best_pred).tolist()
        fpr, tpr, _ = roc_curve(yc_test, best_prob)
        prec_curve, rec_curve, _ = precision_recall_curve(yc_test, best_prob)

        # Top features from best regressor
        est = best_reg_pipe.named_steps["reg"]
        feat_names = best_reg_pipe.named_steps["prep"].get_feature_names_out()
        if hasattr(est, "feature_importances_"):
            top_feats = _group_feature_importance(feat_names, est.feature_importances_, cols)
        elif hasattr(est, "coef_"):
            top_feats = _group_feature_importance(feat_names, est.coef_, cols)
        else:
            top_feats = {}

        # Allowed options and numeric ranges from training data only
        allowed_values = {}
        numeric_ranges = {}
        for col in cols:
            if df[col].dtype == "object" or str(df[col].dtype) == "str":
                allowed_values[col] = sorted(df.loc[train_idx, col].dropna().unique().tolist())
            else:
                numeric_ranges[col] = [
                    float(df.loc[train_idx, col].min()),
                    float(df.loc[train_idx, col].max()),
                ]

        sample_row = {
            c: (df.loc[test_idx[0], c].item() if hasattr(df.loc[test_idx[0], c], "item") else df.loc[test_idx[0], c])
            for c in cols
        }

        track_summary["feature_sets"][fs_name] = {
            "features": cols,
            "reg_model_file": reg_file,
            "cls_model_file": cls_file,
            "selected_regressor": best_reg_name,
            "selected_classifier": best_cls_name,
            "uncertainty_rmse": round(best_rmse, 3),
            "regression_comparison": reg_comparison,
            "classification_comparison": cls_comparison,
            "confusion_matrix": cm,
            "roc_curve": {
                "fpr": [round(float(x), 4) for x in fpr[::max(1, len(fpr) // 30)]],
                "tpr": [round(float(x), 4) for x in tpr[::max(1, len(tpr) // 30)]],
            },
            "pr_curve": {
                "precision": [round(float(x), 4) for x in prec_curve[::max(1, len(prec_curve) // 30)]],
                "recall": [round(float(x), 4) for x in rec_curve[::max(1, len(rec_curve) // 30)]],
            },
            "top_features": top_feats,
            "allowed_values": allowed_values,
            "numeric_ranges": numeric_ranges,
            "sample_test_row": sample_row,
            "sample_actual_g3": float(yr_test.iloc[0]),
        }

    return track_summary


def main():
    math_path = PROJECT_ROOT / "data/processed/student_math_clean.csv"
    por_path = PROJECT_ROOT / "data/processed/student_por_clean.csv"

    metadata = {
        "model_family": "UCI Student Performance (G3 Grade & Pass/At-Risk)",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "versions": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
        "feature_descriptions": FEATURE_DESCRIPTIONS,
        "tracks": {
            "math": train_subject_track("math", math_path),
            "portuguese": train_subject_track("por", por_path),
        },
        "leakage_note": (
            "Math and Portuguese datasets share 382 overlapping students and are trained separately. "
            "The 'early' feature set excludes G1 and G2 to avoid mid-term grade leakage."
        ),
    }

    meta_path = MODELS_DIR / "academic_performance_metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("Saved:", meta_path)
    for k, tr in metadata["tracks"].items():
        print(f"Track {k}: rows={tr['total_rows']} (train={tr['n_train']}, test={tr['n_test']})")
        for fs, fdata in tr["feature_sets"].items():
            print(
                f"  [{fs}] best reg={fdata['selected_regressor']} (RMSE={fdata['uncertainty_rmse']}) | "
                f"best cls={fdata['selected_classifier']} (AUC={max(c['roc_auc'] for c in fdata['classification_comparison'])})"
            )


if __name__ == "__main__":
    main()
