from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.predictor import load_metadata
from backend.core.config import APP_NAME, APP_VERSION, get_database_path
from backend.database.connection import get_connection
from backend.database.migrations import DEFAULT_SETTINGS

router = APIRouter(tags=["Settings"])


class SettingsUpdate(BaseModel):
    settings: dict[str, str]


@router.get("/settings")
def get_settings():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT setting_key, setting_value FROM app_settings ORDER BY setting_key"
        ).fetchall()
        student_cnt = connection.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        pred_cnt = connection.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
        doc_cnt = connection.execute("SELECT COUNT(*) FROM uploaded_documents").fetchone()[0]

    db_path = get_database_path()
    db_size_kb = round(db_path.stat().st_size / 1024, 1) if db_path.exists() else 0.0
    meta = load_metadata()

    return {
        "settings": {r["setting_key"]: r["setting_value"] for r in rows},
        "defaults": DEFAULT_SETTINGS,
        "storage": {
            "database_filename": db_path.name,
            "database_size_kb": db_size_kb,
            "students_count": student_cnt,
            "predictions_count": pred_cnt,
            "uploaded_documents_count": doc_cnt,
            "local_only": True,
        },
        "application": {
            "name": APP_NAME,
            "version": APP_VERSION,
            "primary_model": meta.get("model_name", "Logistic Regression"),
            "feature_set": meta.get("feature_set", "sem1"),
            "scikit_learn": meta.get("versions", {}).get("scikit_learn"),
        },
    }


@router.put("/settings")
def update_settings(payload: SettingsUpdate):
    if not payload.settings:
        raise HTTPException(status_code=422, detail="No settings provided.")

    numeric_bounds = {
        "pass_percentage": (0, 100),
        "weak_threshold": (0, 100),
        "good_threshold": (0, 100),
        "required_attendance": (0, 100),
        "gpa_scale": (1, 100),
        "study_hours": (1, 80),
        "alert_threshold": (0.05, 0.95),
    }

    for key, val in payload.settings.items():
        if key not in DEFAULT_SETTINGS and key not in ("llm_endpoint",):
            raise HTTPException(status_code=422, detail=f"Unknown setting key: {key}")
        if key in numeric_bounds:
            try:
                num = float(val)
                low, high = numeric_bounds[key]
                if not (low <= num <= high):
                    raise ValueError
            except ValueError as exc:
                raise HTTPException(
                    status_code=422,
                    detail=f"Setting '{key}' must be between {numeric_bounds[key][0]} and {numeric_bounds[key][1]}.",
                ) from exc
        if key == "theme" and val not in ("dark", "light"):
            raise HTTPException(status_code=422, detail="Theme must be 'dark' or 'light'.")

    with get_connection() as connection:
        for key, val in payload.settings.items():
            connection.execute(
                """
                INSERT INTO app_settings (setting_key, setting_value)
                VALUES (?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
                """,
                (key, str(val)),
            )

    return get_settings()


@router.get("/about")
def get_about():
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "summary": (
            "EduPredict is a local Windows desktop academic analytics and student dropout "
            "prediction application designed to help educators and counsellors identify "
            "at-risk students early and plan targeted academic support."
        ),
        "tech_stack": {
            "frontend": ["React 19", "TypeScript", "Vite", "Tailwind CSS", "Lucide Icons"],
            "backend": ["Python 3.14", "FastAPI", "Uvicorn", "Pydantic", "SQLite"],
            "ml_and_pdf": ["Scikit-learn 1.9.1", "Pandas", "NumPy", "Joblib", "PyMuPDF", "pdfplumber", "ReportLab"],
        },
        "datasets": [
            {
                "name": "UCI Predict Students' Dropout and Academic Success (ID: 697)",
                "citation": "Realinho, V., Machado, J., Baptista, L., & Martins, M. V. (2021). UCI Machine Learning Repository. DOI: 10.24432/C5MC89",
                "usage": "Primary sem1 Logistic Regression dropout prediction model (4,424 records).",
            },
            {
                "name": "UCI Student Performance (Mathematics & Portuguese)",
                "citation": "Cortez, P., & Silva, A. (2008). Using Data Mining to Predict Secondary School Student Performance. FUBUTEC 2008.",
                "usage": "Separate Academic Performance (G3 grade & pass/at-risk) prediction models (395 Math, 649 Portuguese).",
            },
        ],
        "research_references": [
            {
                "title": "Edupredict: A Comparative Data Analytics Framework for Student Academic Performance Prediction Using Machine Learning Algorithms",
                "authors": "Temilade, O. A., Segun, O. M., Olayinka, L. O., Teminijesu, O.-P. O., & Funmilayo, O. T.",
                "year": 2026,
                "venue": "Journal of Institutional Research, Big Data Analytics and Innovation, 2(3), 385–397",
                "doi": "10.5281/zenodo.22981408",
                "note": "Reference framework evaluated on synthetic data; not presented as EduPredict's own dataset results.",
            },
            {
                "title": "Literature Survey on Educational Dropout Prediction",
                "authors": "Kumar, M., Singh, A. J., & Handa, D.",
                "year": 2017,
                "venue": "International Journal of Education and Management Engineering (IJEME), 7(2), 8–19",
                "doi": "10.5815/ijeme.2017.02.02",
                "note": "EDM background survey on dropout indicators and classification methods.",
            },
        ],
        "limitations": [
            "The dropout model was trained on records from one Portuguese higher-education institution; course codes and grade scales reflect that institution.",
            "Model probabilities trained with class_weight='balanced' are screening signals rather than calibrated real-world probabilities.",
            "Rule-based PDF extraction may misread unusual layouts; human review is required before importing.",
            "EduPredict is strictly a decision-support tool and must never independently determine a student's academic future.",
        ],
    }
