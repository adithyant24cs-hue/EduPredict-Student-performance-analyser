PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT UNIQUE NOT NULL,
    student_name TEXT NOT NULL,
    department TEXT,
    semester INTEGER,
    email TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS academic_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    semester INTEGER NOT NULL,
    subject TEXT NOT NULL,
    marks REAL,
    max_marks REAL,
    attendance REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(student_id) REFERENCES students(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    risk_score REAL,
    risk_level TEXT,
    model_version TEXT,
    prediction_type TEXT DEFAULT 'dropout',
    details_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(student_id) REFERENCES students(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    recommendation TEXT NOT NULL,
    category TEXT,
    priority TEXT,
    reason TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(student_id) REFERENCES students(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS uploaded_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    processing_status TEXT,
    file_size INTEGER,
    mime_type TEXT,
    extraction_method TEXT,
    records_extracted INTEGER DEFAULT 0,
    summary_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS datasets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source TEXT,
    description TEXT,
    target_column TEXT,
    feature_columns_json TEXT,
    dataset_version TEXT DEFAULT '1.0',
    file_path TEXT,
    row_count INTEGER DEFAULT 0,
    column_count INTEGER DEFAULT 0,
    schema_json TEXT,
    associated_model TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    report_type TEXT DEFAULT 'student',
    title TEXT,
    format TEXT DEFAULT 'pdf',
    report_path TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(student_id) REFERENCES students(id)
        ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS model_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    version TEXT NOT NULL,
    metadata_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    message TEXT,
    category TEXT DEFAULT 'system',
    severity TEXT DEFAULT 'info',
    source_key TEXT,
    is_read INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT
);

CREATE TABLE IF NOT EXISTS batch_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_uid TEXT UNIQUE NOT NULL,
    module TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    file_format TEXT NOT NULL,
    model_version TEXT,
    file_hash TEXT,
    total_records INTEGER DEFAULT 0,
    valid_records INTEGER DEFAULT 0,
    processed_records INTEGER DEFAULT 0,
    succeeded_records INTEGER DEFAULT 0,
    failed_records INTEGER DEFAULT 0,
    skipped_records INTEGER DEFAULT 0,
    progress_pct REAL DEFAULT 0.0,
    status TEXT DEFAULT 'staged',
    cancel_requested INTEGER DEFAULT 0,
    config_json TEXT,
    summary_json TEXT,
    error_summary TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS batch_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    row_index INTEGER NOT NULL,
    record_key TEXT,
    student_code TEXT,
    student_name TEXT,
    raw_data_json TEXT NOT NULL,
    normalized_data_json TEXT,
    result_json TEXT,
    status TEXT DEFAULT 'valid',
    error_message TEXT,
    prediction_id INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(batch_id) REFERENCES batch_jobs(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_student_records
ON academic_records(student_id);

CREATE INDEX IF NOT EXISTS idx_prediction_student
ON predictions(student_id);

CREATE INDEX IF NOT EXISTS idx_notifications_read
ON notifications(is_read, created_at);

CREATE INDEX IF NOT EXISTS idx_batch_jobs_module
ON batch_jobs(module, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_batch_items_batch_status
ON batch_items(batch_id, status, row_index);
