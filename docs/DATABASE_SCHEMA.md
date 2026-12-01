# EduPredict Database Schema

EduPredict stores all application data locally in SQLite at `%EDUPREDICT_DATA_DIR%/edupredict.db` (default: `%USERPROFILE%\.edupredict\edupredict.db`), with `PRAGMA foreign_keys = ON`. Schema creation and idempotent column upgrades are managed automatically on FastAPI startup by [`backend/database/migrations.py`](../../backend/database/migrations.py).

## Tables

### 1. `students`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | INTEGER | `PRIMARY KEY AUTOINCREMENT` | Internal DB key |
| `student_id` | TEXT | `UNIQUE NOT NULL` | Institutional student ID / USN |
| `student_name` | TEXT | `NOT NULL` | Student full name |
| `department` | TEXT | Nullable | Academic department / program |
| `semester` | INTEGER | Nullable | Current semester (1–12) |
| `email` | TEXT | Nullable | Validated email if supplied |
| `created_at` | TEXT | `DEFAULT CURRENT_TIMESTAMP` | Registration timestamp |

### 2. `academic_records`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | INTEGER | `PRIMARY KEY AUTOINCREMENT` | Record ID |
| `student_id` | INTEGER | `NOT NULL`, FK -> `students(id) ON DELETE CASCADE` | Indexed (`idx_student_records`) |
| `semester` | INTEGER | `NOT NULL` | Semester number |
| `subject` | TEXT | `NOT NULL` | Subject name |
| `marks` | REAL | Nullable | Marks obtained |
| `max_marks` | REAL | Nullable | Maximum marks (`marks <= max_marks`) |
| `attendance` | REAL | Nullable | Attendance % (0–100) |
| `created_at` | TEXT | `DEFAULT CURRENT_TIMESTAMP` | Entry timestamp |

### 3. `predictions`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | INTEGER | `PRIMARY KEY AUTOINCREMENT` | Prediction ID |
| `student_id` | INTEGER | `NOT NULL`, FK -> `students(id) ON DELETE CASCADE` | Indexed (`idx_prediction_student`) |
| `risk_score` | REAL | Nullable | Predicted probability (0.0–1.0) |
| `risk_level` | TEXT | Nullable | `Low`, `Medium`, or `High` |
| `model_version` | TEXT | Nullable | e.g., `sem1-logistic-regression` |
| `prediction_type` | TEXT | `DEFAULT 'dropout'` | Model family tag |
| `details_json` | TEXT | Nullable | Drivers, threshold, warnings, explanation |
| `batch_item_id` | INTEGER | Nullable | Links prediction to bulk batch item to prevent duplicates on retry |
| `created_at` | TEXT | `DEFAULT CURRENT_TIMESTAMP` | Historical runs never overwritten |

### 4. `datasets`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | INTEGER | `PRIMARY KEY AUTOINCREMENT` | Dataset registry ID |
| `name` | TEXT | `NOT NULL` | Display name |
| `source` | TEXT | Nullable | `built-in` or `uploaded` |
| `description` | TEXT | Nullable | Notes |
| `target_column` | TEXT | Nullable | Target variable name |
| `feature_columns_json` | TEXT | Nullable | JSON list of feature columns |
| `dataset_version` | TEXT | `DEFAULT '1.0'` | Version identifier |
| `file_path` | TEXT | Nullable | Local CSV/Excel path |
| `row_count` | INTEGER | `DEFAULT 0` | Row count |
| `column_count` | INTEGER | `DEFAULT 0` | Column count |
| `schema_json` | TEXT | Nullable | Profile, missingness, compatibility |
| `associated_model` | TEXT | Nullable | Compatible model identifier |
| `created_at` | TEXT | `DEFAULT CURRENT_TIMESTAMP` | Registration timestamp |

### 5. `uploaded_documents`
Tracks PDF Intelligence uploads (`filename`, `processing_status`, `file_size`, `mime_type`, `extraction_method`, `records_extracted`, `summary_json`, `created_at`).

### 6. `reports`
Audit log of generated PDF/CSV reports (`student_id` `ON DELETE SET NULL`, `report_type`, `title`, `format`, `report_path`, `created_at`).

### 7. `model_versions`
Registered model versions (`model_name`, `version`, `metadata_json`, `created_at`).

### 8. `notifications`
Deduplicated system/risk notifications (`title`, `message`, `category`, `severity`, `source_key`, `is_read`, `created_at`; indexed via `idx_notifications_read`).

### 9. `app_settings`
Key-value persistent application configuration (`setting_key PRIMARY KEY`, `setting_value`).

### 10. `recommendations`
Stored recommendation entries (`student_id`, `recommendation`, `category`, `priority`, `reason`, `created_at`).

### 11. `batch_jobs`
Tracks bulk upload and batch execution runs across `pdf_intelligence`, `dropout_prediction`, and `academic_prediction`:
- `id`, `batch_uid` (`UNIQUE NOT NULL`), `module`, `original_filename`, `file_format`, `model_version`, `file_hash`, `total_records`, `valid_records`, `processed_records`, `succeeded_records`, `failed_records`, `skipped_records`, `progress_pct`, `status`, `cancel_requested`, `config_json`, `summary_json`, `error_summary`, `created_at`, `completed_at` (indexed via `idx_batch_jobs_module`).

### 12. `batch_items`
Tracks individual student/marksheet records inside a batch (`batch_id` FK -> `batch_jobs(id) ON DELETE CASCADE`, `row_index`, `record_key`, `student_code`, `student_name`, `raw_data_json`, `normalized_data_json`, `result_json`, `status`, `error_message`, `prediction_id`, `created_at`; indexed via `idx_batch_items_batch_status`).
