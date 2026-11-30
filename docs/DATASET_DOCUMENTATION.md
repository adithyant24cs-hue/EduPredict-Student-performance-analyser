# EduPredict Dataset Documentation

EduPredict strictly separates incompatible educational datasets and preserves provenance for all benchmark and uploaded files.

## 1. Built-In Datasets

| File | Source | Rows | Cols | Target | Notes |
|---|---|---|---|---|---|
| `data/processed/dropout_clean.csv` | UCI Dataset 697 (Realinho et al., 2021) | 4,424 | 37 | `Target` (`Dropout` / `Graduate` / `Enrolled`) | Cleaned copy used to train `dropout_pipeline_sem1.joblib`. Zero missing values. |
| `data/raw/student-mat.csv` & `data/processed/student_math_clean.csv` | UCI Student Performance (Cortez & Silva, 2008) | 395 | 33 / 34 | `G3` (0–20) | Portuguese secondary-school Math course grades (`G1`, `G2`, `G3`, mean `G3 = 10.42`, 38 zero scores). |
| `data/raw/student-por.csv` & `data/processed/student_por_clean.csv` | UCI Student Performance (Cortez & Silva, 2008) | 649 | 33 / 34 | `G3` (0–20) | Portuguese language course grades (mean `G3 = 11.91`, 15 zero scores). |
| `data/raw/student-merge.R` & `data/raw/student.txt` | UCI Student Performance | — | — | — | Documents the 382 students appearing in both Math and Portuguese datasets. |

## 2. Schema Compatibility & Isolation Rules
1. `dropout_clean.csv` (higher-education coded attributes + 1st/2nd semester curricular units) and `student-mat.csv`/`student-por.csv` (secondary-school demographic/study attributes + `G1`/`G2`/`G3`) represent different populations and schemas and are **never merged**.
2. Raw `datasets/data.csv` and `datasets/dropout_raw.csv` contain a trailing tab on `"Daytime/evening attendance\t"` and `"Nacionality"`; the cleaned `data/processed/dropout_clean.csv` resolves both.
3. User-uploaded CSV/Excel datasets via the **Dataset Management** module are profiled independently (column types, missing counts, duplicate rows, schema compatibility check) and stored inside `%EDUPREDICT_DATA_DIR%/datasets/`.
