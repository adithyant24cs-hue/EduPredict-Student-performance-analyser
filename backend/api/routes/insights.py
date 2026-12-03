import os

from fastapi import APIRouter

from app.predictor import load_metadata
from backend.database.connection import get_connection

router = APIRouter(tags=["AI Insights"])


@router.get("/insights/overview")
def get_insights_overview():
    """
    Deterministic, explainable insights derived from actual SQLite records
    and saved model metadata. Never fabricates LLM claims.
    """
    with get_connection() as connection:
        attention_rows = connection.execute(
            """
            SELECT s.id, s.student_id AS student_code, s.student_name, s.department,
                   p.risk_score, p.risk_level, p.created_at
            FROM predictions p
            INNER JOIN (
                SELECT student_id, MAX(id) AS latest_id
                FROM predictions
                WHERE COALESCE(prediction_type, 'dropout') = 'dropout'
                GROUP BY student_id
            ) latest ON p.id = latest.latest_id
            JOIN students s ON s.id = p.student_id
            WHERE p.risk_level IN ('High', 'Medium')
            ORDER BY p.risk_score DESC
            LIMIT 10
            """
        ).fetchall()

        weak_subject_rows = connection.execute(
            """
            SELECT ar.subject,
                   COUNT(*) AS entries,
                   AVG(CASE WHEN ar.max_marks > 0 THEN (ar.marks / ar.max_marks) * 100.0 END) AS avg_pct,
                   AVG(ar.attendance) AS avg_att
            FROM academic_records ar
            WHERE ar.max_marks > 0
            GROUP BY ar.subject
            HAVING avg_pct < 60.0
            ORDER BY avg_pct ASC
            LIMIT 10
            """
        ).fetchall()

        low_att_rows = connection.execute(
            """
            SELECT s.id, s.student_id AS student_code, s.student_name,
                   AVG(ar.attendance) AS avg_att
            FROM academic_records ar
            JOIN students s ON s.id = ar.student_id
            WHERE ar.attendance IS NOT NULL
            GROUP BY s.id
            HAVING avg_att < 75.0
            ORDER BY avg_att ASC
            LIMIT 10
            """
        ).fetchall()

        settings_rows = connection.execute(
            "SELECT setting_key, setting_value FROM app_settings WHERE setting_key IN ('llm_enabled', 'llm_provider')"
        ).fetchall()

    settings_map = {r["setting_key"]: r["setting_value"] for r in settings_rows}
    llm_enabled = str(settings_map.get("llm_enabled", "false")).lower() == "true"
    llm_configured = llm_enabled and bool(os.getenv("EDUPREDICT_LLM_API_KEY"))

    meta = load_metadata()
    top_indicators = [
        {"feature": k, "importance": v}
        for k, v in (meta.get("random_forest_top_features") or {}).items()
    ]

    patterns = []
    if attention_rows:
        high_cnt = sum(1 for r in attention_rows if r["risk_level"] == "High")
        patterns.append(
            f"{len(attention_rows)} assessed student(s) are in High ({high_cnt}) or Medium ({len(attention_rows) - high_cnt}) dropout risk tiers."
        )
    if weak_subject_rows:
        worst = weak_subject_rows[0]
        patterns.append(
            f"Lowest average subject score in database is {worst['subject']} ({worst['avg_pct']:.1f}% across {worst['entries']} record(s))."
        )
    if low_att_rows:
        patterns.append(
            f"{len(low_att_rows)} student(s) currently have recorded attendance below 75%."
        )
    if not patterns:
        patterns.append("No high-risk predictions or failing subject averages detected in current records.")

    return {
        "engine_mode": "llm_assisted" if llm_configured else "deterministic_rule_based",
        "llm_enabled": llm_enabled,
        "llm_configured": llm_configured,
        "llm_status_note": (
            "Optional external LLM is enabled."
            if llm_configured
            else "Insights are generated locally using transparent, deterministic rules and model feature weights. No external AI service is called."
        ),
        "students_requiring_attention": [dict(r) for r in attention_rows],
        "weak_subject_patterns": [
            {
                "subject": r["subject"],
                "entries": r["entries"],
                "average_percentage": round(float(r["avg_pct"]), 2),
                "average_attendance": round(float(r["avg_att"]), 2) if r["avg_att"] is not None else None,
            }
            for r in weak_subject_rows
        ],
        "low_attendance_students": [
            {
                "id": r["id"],
                "student_code": r["student_code"],
                "student_name": r["student_name"],
                "average_attendance": round(float(r["avg_att"]), 2),
            }
            for r in low_att_rows
        ],
        "top_model_risk_indicators": top_indicators,
        "institutional_patterns": patterns,
    }
