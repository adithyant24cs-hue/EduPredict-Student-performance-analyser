const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (typeof window !== "undefined" && window.location.port !== "5173"
    ? "/api"
    : "http://127.0.0.1:8000/api");

export interface HealthResponse {
  application: string;
  version?: string;
  status: string;
  database?: string;
}

export interface ActivityPoint {
  date: string;
  predictions: number;
  high_risk: number;
  avg_probability: number | null;
}

export interface RecentPredictionItem {
  id: number;
  student_id: number;
  student_code: string;
  student_name: string;
  risk_score: number;
  risk_level: "Low" | "Medium" | "High" | string;
  model_version: string;
  created_at: string;
}

export interface Student {
  id: number;
  student_id: string;
  student_name: string;
  department: string | null;
  semester: number | null;
  email: string | null;
  created_at: string;
  latest_risk_score?: number | null;
  latest_risk_level?: string | null;
  last_predicted_at?: string | null;
  records_count?: number;
  predictions_count?: number;
}

export interface DepartmentCount {
  department: string;
  count: number;
}

export interface ModelOverview {
  model_name: string;
  feature_set: string;
  n_features: number;
  alert_threshold: number;
  roc_auc: number | null;
  recall_at_threshold: number | null;
  precision_at_threshold: number | null;
  n_train: number | null;
  n_test: number | null;
}

export interface DashboardSummary {
  total_students: number;
  total_predictions: number;
  all_time_predictions?: number;
  students_with_predictions: number;
  students_awaiting_prediction?: number;
  high_risk_students: number;
  medium_risk_students: number;
  low_risk_students: number;
  academic_assessed?: number;
  academic_at_risk?: number;
  academic_on_track?: number;
  average_dropout_probability: number | null;
  days_filter?: number | null;
  activity_over_time?: ActivityPoint[];
  recent_predictions?: RecentPredictionItem[];
  recent_students?: Student[];
  department_breakdown?: DepartmentCount[];
  model_overview?: ModelOverview;
}

export interface StudentsListResponse {
  items: Student[];
  total: number;
  departments?: string[];
}

export interface AcademicRecord {
  id: number;
  student_id?: number;
  semester: number;
  subject: string;
  marks: number;
  max_marks: number | null;
  attendance: number | null;
  created_at: string;
}

export interface StudentPredictionRecord {
  id: number;
  risk_score: number;
  risk_level: string;
  model_version: string;
  prediction_type?: string;
  created_at: string;
}

export interface StudentDetailResponse {
  student: Student;
  academic_records: AcademicRecord[];
  predictions: StudentPredictionRecord[];
  latest_prediction: StudentPredictionRecord | null;
}

export interface StudentPayload {
  student_id: string;
  student_name: string;
  department?: string | null;
  semester?: number | null;
  email?: string | null;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);

  if (!response.ok) {
    let detail = `Request failed: HTTP ${response.status}`;
    try {
      const payload = (await response.json()) as {
        detail?: string;
        errors?: Array<{ field?: string; message?: string }>;
      };
      if (payload?.errors?.length) {
        detail = payload.errors.map((e) => e.message).filter(Boolean).join(" ");
      } else if (payload?.detail) {
        detail = payload.detail;
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new ApiError(detail, response.status);
  }

  return response.json() as Promise<T>;
}

export function getHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}

export function getDashboardSummary(days?: number | null): Promise<DashboardSummary> {
  const query = days ? `?days=${days}` : "";
  return apiRequest<DashboardSummary>(`/dashboard/summary${query}`);
}

export function getStudents(params?: {
  search?: string;
  department?: string;
  semester?: number | null;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
  limit?: number;
  offset?: number;
}): Promise<StudentsListResponse> {
  const sp = new URLSearchParams();
  if (params?.search) sp.set("search", params.search);
  if (params?.department) sp.set("department", params.department);
  if (params?.semester) sp.set("semester", String(params.semester));
  if (params?.sort_by) sp.set("sort_by", params.sort_by);
  if (params?.sort_dir) sp.set("sort_dir", params.sort_dir);
  if (params?.limit != null) sp.set("limit", String(params.limit));
  if (params?.offset != null) sp.set("offset", String(params.offset));
  const qs = sp.toString();
  return apiRequest<StudentsListResponse>(`/students${qs ? `?${qs}` : ""}`);
}

export function getStudentDetail(id: number): Promise<StudentDetailResponse> {
  return apiRequest<StudentDetailResponse>(`/students/${id}`);
}

export function createStudent(
  payload: StudentPayload
): Promise<{ message: string; student: Student }> {
  return apiRequest("/students", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function updateStudent(
  id: number,
  payload: Partial<StudentPayload>
): Promise<{ message: string; student: Student }> {
  return apiRequest(`/students/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteStudent(
  id: number
): Promise<{ message: string; deleted_id: number }> {
  return apiRequest(`/students/${id}`, { method: "DELETE" });
}

export function deleteAllStudents(): Promise<{
  message: string;
  deleted_count: number;
}> {
  return apiRequest("/students", { method: "DELETE" });
}

export function getStudentsExportUrl(params?: {
  search?: string;
  department?: string;
  semester?: number | null;
}): string {
  const sp = new URLSearchParams();
  if (params?.search) sp.set("search", params.search);
  if (params?.department) sp.set("department", params.department);
  if (params?.semester) sp.set("semester", String(params.semester));
  const qs = sp.toString();
  return `${API_BASE_URL}/students/export${qs ? `?${qs}` : ""}`;
}

// ---------- PDF Intelligence ----------
export interface PdfQualityIssue {
  level: "error" | "warning";
  message: string;
}

export interface PdfAnalysisResponse {
  ok: boolean;
  document_id?: number;
  filename?: string;
  method?: string;
  pages?: number;
  ocr_available?: boolean;
  info?: Record<string, string | number | null>;
  subjects?: Array<Record<string, string | number | null>>;
  semester_gpas?: Array<{ semester: number; sgpa: number }>;
  warnings?: string[];
  errors?: string[];
  quality_report?: {
    extraction_method: string;
    pages: number;
    ocr_engine_available: boolean;
    total_rows: number;
    detected_fields_count: number;
    missing_fields_count: number;
    missing_fields: string[];
    column_profiles: Array<{
      column: string;
      detected_type: string;
      non_null: number;
      missing: number;
    }>;
    duplicate_rows_count: number;
    error_count: number;
    warning_count: number;
    issues: PdfQualityIssue[];
    dropout_model_compatible: boolean;
    compatibility_note: string;
  };
  previews?: Array<{
    page: number;
    width: number;
    height: number;
    image_data_url: string;
  }>;
  raw_text_preview?: string;
}

export interface UploadedDocumentItem {
  id: number;
  filename: string;
  processing_status: string;
  file_size: number | null;
  extraction_method: string | null;
  records_extracted: number;
  created_at: string;
}

export async function analyzePdf(
  file: File,
  useOcr = false
): Promise<PdfAnalysisResponse> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("use_ocr", String(useOcr));
  return apiRequest<PdfAnalysisResponse>("/pdf/analyze", {
    method: "POST",
    body: formData,
  });
}

export function validatePdfData(
  info: Record<string, unknown>,
  subjects: Array<Record<string, unknown>>
): Promise<{
  ok: boolean;
  issues: PdfQualityIssue[];
  error_count: number;
  warning_count: number;
}> {
  return apiRequest("/pdf/validate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ info, subjects }),
  });
}

export function importPdfData(payload: {
  document_id?: number;
  target_student_db_id?: number | null;
  create_new_student: boolean;
  info: Record<string, unknown>;
  subjects: Array<Record<string, unknown>>;
}): Promise<{
  ok: boolean;
  student: Student;
  imported_count: number;
  skipped_rows: string[];
}> {
  return apiRequest("/pdf/import", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getUploadedDocuments(): Promise<{
  items: UploadedDocumentItem[];
  total: number;
}> {
  return apiRequest("/pdf/documents");
}

export function deleteUploadedDocument(
  id: number
): Promise<{ message: string; deleted_id: number }> {
  return apiRequest(`/pdf/documents/${id}`, { method: "DELETE" });
}

export function getPdfAnalysisReportUrl(id: number, format: "pdf" | "json" = "pdf"): string {
  return `${API_BASE_URL}/pdf/documents/${id}/report?format=${format}`;
}

export function batchPredictPdf(
  records: Array<Record<string, unknown>>
): Promise<{
  ok: boolean;
  compatible?: boolean;
  error?: string;
  missing_columns?: string[];
  total?: number;
  succeeded?: number;
  results?: Array<DropoutPredictionResult & { row_index: number }>;
}> {
  return apiRequest("/pdf/batch-predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(records),
  });
}

export function batchPredictDropout(
  rows: Array<Record<string, unknown>>
): Promise<{
  total: number;
  succeeded: number;
  failed: number;
  items: Array<DropoutPredictionResult & { row_index: number }>;
}> {
  return apiRequest("/predictions/dropout/batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(rows),
  });
}

// ---------- Dataset Management ----------
export interface DatasetRegistryItem {
  id: number;
  name: string;
  source: string;
  description: string | null;
  target_column: string | null;
  feature_columns: string[];
  dataset_version: string;
  row_count: number;
  column_count: number;
  associated_model: string | null;
  schema_compatibility: string;
  duplicate_rows: number;
  total_missing_cells: number;
  created_at: string;
}

export interface DatasetProfileResponse {
  id: number;
  name: string;
  source: string;
  description: string | null;
  dataset_version: string;
  target_column: string | null;
  associated_model: string | null;
  profile: {
    row_count: number;
    column_count: number;
    duplicate_rows: number;
    total_missing_cells: number;
    schema_compatibility: string;
    columns: Array<{
      name: string;
      dtype: string;
      non_null: number;
      missing: number;
      missing_pct: number;
      unique: number;
    }>;
  };
  target_summary:
    | { kind: "regression"; min: number; max: number; mean: number; std: number }
    | { kind: "classification"; class_counts: Record<string, number> }
    | null;
}

export function getDatasets(): Promise<{
  items: DatasetRegistryItem[];
  total: number;
}> {
  return apiRequest("/datasets");
}

export async function uploadDataset(payload: {
  file: File;
  name?: string;
  description?: string;
  target_column?: string;
}): Promise<{ message: string; id: number; name: string }> {
  const formData = new FormData();
  formData.append("file", payload.file);
  if (payload.name) formData.append("name", payload.name);
  if (payload.description) formData.append("description", payload.description);
  if (payload.target_column) formData.append("target_column", payload.target_column);
  return apiRequest("/datasets/upload", {
    method: "POST",
    body: formData,
  });
}

export function getDatasetPreview(
  id: number,
  limit = 20,
  offset = 0
): Promise<{
  id: number;
  name: string;
  columns: string[];
  total_rows: number;
  rows: Array<Record<string, unknown>>;
}> {
  return apiRequest(`/datasets/${id}/preview?limit=${limit}&offset=${offset}`);
}

export function getDatasetProfile(id: number): Promise<DatasetProfileResponse> {
  return apiRequest(`/datasets/${id}/profile`);
}

export function updateDatasetConfig(
  id: number,
  payload: {
    target_column?: string | null;
    description?: string | null;
    dataset_version?: string | null;
  }
): Promise<DatasetProfileResponse> {
  return apiRequest(`/datasets/${id}/config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function cleanDatasetPreview(
  id: number,
  payload: { drop_duplicates: boolean; drop_missing_rows: boolean }
): Promise<{
  original_rows: number;
  resulting_rows: number;
  duplicates_removed: number;
  missing_rows_removed: number;
  remaining_missing_cells: number;
}> {
  return apiRequest(`/datasets/${id}/clean-preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function splitDatasetPreview(
  id: number,
  payload: { test_size: number; random_state: number; stratify: boolean }
): Promise<{
  total_rows: number;
  train_rows: number;
  test_rows: number;
  test_size: number;
  random_state: number;
  stratified: boolean;
  target_column: string | null;
  train_distribution: Record<string, number> | null;
  test_distribution: Record<string, number> | null;
}> {
  return apiRequest(`/datasets/${id}/split-preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function exportDatasetUrl(id: number): string {
  return `${API_BASE_URL}/datasets/${id}/export`;
}

export function deleteDataset(
  id: number
): Promise<{ message: string; deleted_id: number }> {
  return apiRequest(`/datasets/${id}`, { method: "DELETE" });
}

// ---------- Dropout Prediction & History ----------
export interface FormFieldSpec {
  name: string;
  kind: "select" | "number";
  options?: number[];
  min?: number;
  max?: number;
  step?: number;
  is_int?: boolean;
  help?: string;
}

export interface PredictionSchemaResponse {
  ok: boolean;
  model_version: string;
  model_name: string;
  feature_set: string;
  alert_threshold: number;
  required_features: string[];
  total_features: number;
  form_groups: Array<{ title: string; fields: FormFieldSpec[] }>;
  code_labels: Record<string, Record<string, string>>;
  yes_no_features: string[];
  smoke_test_sample: Record<string, number> | null;
}

export interface DropoutPredictionResult {
  ok: boolean;
  error?: string | null;
  missing_features?: string[];
  invalid_features?: Record<string, string>;
  warnings?: string[];
  dropout_probability?: number | null;
  flagged?: boolean | null;
  risk_level?: string | null;
  alert_threshold?: number;
  drivers_up?: string[];
  drivers_down?: string[];
  explanation?: string[];
  disclaimer?: string;
  model_version?: string;
  prediction_record?: {
    id: number;
    student_id: number;
    model_version: string;
    saved: boolean;
  };
}

export interface PredictionHistoryItem {
  id: number;
  student_id: number;
  student_name: string;
  student_code: string;
  department: string | null;
  risk_score: number;
  risk_level: string;
  model_version: string;
  prediction_type?: string;
  created_at: string;
  details?: {
    flagged?: boolean;
    alert_threshold?: number;
    drivers_up?: string[];
    drivers_down?: string[];
    warnings?: string[];
    explanation?: string[];
  } | null;
}

export function getDropoutSchema(): Promise<PredictionSchemaResponse> {
  return apiRequest("/predictions/schema");
}

export function predictDropout(
  features: Record<string, unknown>,
  studentId?: number | null
): Promise<DropoutPredictionResult> {
  const qs = studentId ? `?student_id=${studentId}` : "";
  return apiRequest(`/predictions/dropout${qs}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(features),
  });
}

export function getPredictionHistory(params?: {
  student_id?: number;
  risk_level?: string;
  search?: string;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
  limit?: number;
  offset?: number;
}): Promise<{ items: PredictionHistoryItem[]; total: number }> {
  const sp = new URLSearchParams();
  if (params?.student_id) sp.set("student_id", String(params.student_id));
  if (params?.risk_level) sp.set("risk_level", params.risk_level);
  if (params?.search) sp.set("search", params.search);
  if (params?.sort_by) sp.set("sort_by", params.sort_by);
  if (params?.sort_dir) sp.set("sort_dir", params.sort_dir);
  if (params?.limit != null) sp.set("limit", String(params.limit));
  if (params?.offset != null) sp.set("offset", String(params.offset));
  const qs = sp.toString();
  return apiRequest(`/predictions/history${qs ? `?${qs}` : ""}`);
}

export function getPredictionHistoryExportUrl(params?: {
  risk_level?: string;
  search?: string;
}): string {
  const sp = new URLSearchParams();
  if (params?.risk_level) sp.set("risk_level", params.risk_level);
  if (params?.search) sp.set("search", params.search);
  const qs = sp.toString();
  return `${API_BASE_URL}/predictions/history/export${qs ? `?${qs}` : ""}`;
}

// ---------- Academic Performance Prediction ----------
export interface AcademicTrackFeatureSet {
  features: string[];
  selected_regressor: string;
  selected_classifier: string;
  uncertainty_rmse: number;
  regression_comparison: Array<{
    model: string;
    cv_rmse: number;
    test_mae: number;
    test_rmse: number;
    test_r2: number;
  }>;
  classification_comparison: Array<{
    model: string;
    cv_roc_auc: number;
    accuracy: number;
    precision: number;
    recall: number;
    f1: number;
    roc_auc: number;
  }>;
  top_features: Record<string, number>;
  allowed_values: Record<string, string[]>;
  numeric_ranges: Record<string, [number, number]>;
  sample_test_row: Record<string, string | number>;
  sample_actual_g3: number;
}

export interface AcademicSchemaResponse {
  ok: boolean;
  model_family: string;
  trained_at: string;
  leakage_note: string;
  feature_descriptions: Record<string, string>;
  tracks: Record<
    string,
    {
      subject: string;
      dataset_file: string;
      total_rows: number;
      n_train: number;
      n_test: number;
      pass_threshold_g3: number;
      feature_sets: Record<string, AcademicTrackFeatureSet>;
    }
  >;
}

export interface AcademicPredictionResponse {
  ok: boolean;
  error?: string;
  missing_features?: string[];
  invalid_features?: Record<string, string>;
  subject?: string;
  feature_set?: string;
  regressor_model?: string;
  classifier_model?: string;
  predicted_g3?: number;
  scale_max?: number;
  uncertainty_rmse?: number;
  confidence_interval?: [number, number];
  performance_category?: string;
  at_risk_probability?: number;
  status?: string;
  top_features?: Record<string, number>;
  warnings?: string[];
  recommendations?: string[];
  disclaimer?: string;
}

export function getAcademicPredictionSchema(): Promise<AcademicSchemaResponse> {
  return apiRequest("/academic-prediction/schema");
}

export function predictAcademicPerformance(
  subject: "math" | "portuguese",
  featureSet: "early" | "midterm",
  features: Record<string, unknown>
): Promise<AcademicPredictionResponse> {
  return apiRequest(
    `/academic-prediction/predict?subject=${subject}&feature_set=${featureSet}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(features),
    }
  );
}

// ---------- Student Analytics ----------
export interface StudentPerformanceResponse {
  ok: boolean;
  error?: string;
  student: Student;
  records_found?: number;
  num_subjects?: number;
  average_percentage?: number;
  average_marks?: number;
  highest_marks?: number;
  lowest_marks?: number;
  strongest_subject?: { subject: string; percentage: number };
  weakest_subject?: { subject: string; percentage: number };
  failed_subjects?: string[];
  weak_subjects?: string[];
  band_counts?: Record<string, number>;
  trend?: string;
  trend_change?: number | null;
  attendance?: { value: number; required: number; below_required: boolean } | null;
  pass_percentage?: number;
  weak_threshold?: number;
  good_threshold?: number;
  insights?: string[];
  subject_details?: Array<{
    Subject: string;
    "Marks Obtained": number;
    "Max Marks": number;
    Semester: number | null;
    Percentage: number;
    "Performance Band": string;
  }>;
  semester_summary?: Array<{
    Semester: number | string;
    Subjects: number;
    Average_Percentage: number;
    Failed: number;
  }>;
  raw_records?: AcademicRecord[];
  risk_history?: StudentPredictionRecord[];
  cohort_comparison?: {
    scope: string;
    cohort_students: number;
    cohort_average_percentage: number | null;
    cohort_average_attendance: number | null;
  };
}

export function getStudentPerformance(
  studentId: number
): Promise<StudentPerformanceResponse> {
  return apiRequest(`/analytics/performance/${studentId}`);
}

export function createAcademicRecord(
  studentId: number,
  payload: {
    semester: number;
    subject: string;
    marks: number;
    max_marks: number;
    attendance?: number | null;
  }
): Promise<{ message: string; record: AcademicRecord }> {
  return apiRequest(`/analytics/records/${studentId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteAcademicRecord(
  recordId: number
): Promise<{ message: string; deleted_id: number }> {
  return apiRequest(`/analytics/records/${recordId}`, { method: "DELETE" });
}

// ---------- AI Insights & Recommendations ----------
export interface RecommendationItem {
  priority: "High" | "Medium" | "Low";
  category: string;
  title: string;
  action: string;
  reason: string;
}

export interface StudentRecommendationsResponse {
  ok: boolean;
  student: Student;
  message?: string;
  latest_prediction?: {
    dropout_probability: number;
    risk_level: string;
    model_version: string;
    created_at: string;
  } | null;
  recommendations: {
    items: RecommendationItem[];
    summary: string;
    notes: string[];
  };
  weekly_study_plan: Array<{
    Subject: string;
    "Current %": number;
    "Suggested hours/week": number;
  }>;
  recommendations_text: string;
  hours_per_week?: number;
}

export interface InsightsOverviewResponse {
  engine_mode: string;
  llm_enabled: boolean;
  llm_configured: boolean;
  llm_status_note: string;
  students_requiring_attention: Array<{
    id: number;
    student_code: string;
    student_name: string;
    department: string | null;
    risk_score: number;
    risk_level: string;
    created_at: string;
  }>;
  weak_subject_patterns: Array<{
    subject: string;
    entries: number;
    average_percentage: number;
    average_attendance: number | null;
  }>;
  low_attendance_students: Array<{
    id: number;
    student_code: string;
    student_name: string;
    average_attendance: number;
  }>;
  top_model_risk_indicators: Array<{ feature: string; importance: number }>;
  institutional_patterns: string[];
}

export function getStudentRecommendations(
  studentId: number,
  hoursPerWeek = 15
): Promise<StudentRecommendationsResponse> {
  return apiRequest(
    `/recommendations/${studentId}?hours_per_week=${hoursPerWeek}`
  );
}

export function getInsightsOverview(): Promise<InsightsOverviewResponse> {
  return apiRequest("/insights/overview");
}

// ---------- Reports ----------
export interface ReportHistoryItem {
  id: number;
  student_id: number | null;
  student_name: string | null;
  student_code: string | null;
  report_type: string;
  title: string;
  format: string;
  created_at: string;
}

export function getReportsHistory(): Promise<{
  items: ReportHistoryItem[];
  total: number;
}> {
  return apiRequest("/reports");
}

export function getStudentReportUrl(studentId: number): string {
  return `${API_BASE_URL}/reports/student/${studentId}`;
}

export function getSystemReportUrl(
  reportType: "institutional" | "dropout" | "model" | "dataset",
  format: "pdf" | "csv" = "pdf"
): string {
  return `${API_BASE_URL}/reports/${reportType}?format=${format}`;
}

export function deleteReportLog(id: number): Promise<{ deleted_id: number }> {
  return apiRequest(`/reports/${id}`, { method: "DELETE" });
}

// ---------- Model Evaluation ----------
export interface ThresholdEvalRow {
  threshold: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  flagged_count: number;
  confusion_matrix: number[][];
}

export interface ModelsEvaluationResponse {
  dropout_model: {
    model_name: string;
    version: string;
    dataset: string;
    feature_set: string;
    target: string;
    n_features: number;
    alert_threshold: number;
    training: Record<string, number>;
    test_metrics: Record<string, unknown>;
    model_comparison: Array<{
      feature_set: string;
      model: string;
      accuracy: number;
      precision: number;
      recall: number;
      f1: number;
      roc_auc: number;
    }>;
    random_forest_top_features: Record<string, number>;
    versions: Record<string, string>;
    evaluation: {
      n_test_verified: number;
      test_dropout_rate: number;
      roc_auc: number;
      average_precision: number;
      roc_curve: { fpr: number[]; tpr: number[] };
      pr_curve: { precision: number[]; recall: number[] };
      threshold_comparison: ThresholdEvalRow[];
      logistic_regression_top_features: Record<string, number>;
    };
  };
  academic_models: AcademicSchemaResponse;
}

export function getModelsEvaluation(): Promise<ModelsEvaluationResponse> {
  return apiRequest("/models/evaluation");
}

// ---------- Notifications ----------
export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  category: string;
  severity: string;
  is_read: number;
  created_at: string;
}

export function getNotifications(unreadOnly = false): Promise<{
  items: NotificationItem[];
  total: number;
  unread_count: number;
}> {
  return apiRequest(`/notifications?unread_only=${unreadOnly}`);
}

export function markNotificationRead(id: number): Promise<{ id: number }> {
  return apiRequest(`/notifications/${id}/read`, { method: "POST" });
}

export function markAllNotificationsRead(): Promise<{ message: string }> {
  return apiRequest("/notifications/read-all", { method: "POST" });
}

export function deleteNotification(id: number): Promise<{ deleted_id: number }> {
  return apiRequest(`/notifications/${id}`, { method: "DELETE" });
}

export function clearAllNotifications(): Promise<{ message: string }> {
  return apiRequest("/notifications", { method: "DELETE" });
}

// ---------- Settings & About ----------
export interface SettingsResponse {
  settings: Record<string, string>;
  defaults: Record<string, string>;
  storage: {
    database_filename: string;
    database_size_kb: number;
    students_count: number;
    predictions_count: number;
    uploaded_documents_count: number;
    local_only: boolean;
  };
  application: {
    name: string;
    version: string;
    primary_model: string;
    feature_set: string;
    scikit_learn?: string;
  };
}

export interface AboutResponse {
  name: string;
  version: string;
  summary: string;
  tech_stack: Record<string, string[]>;
  datasets: Array<{ name: string; citation: string; usage: string }>;
  research_references: Array<{
    title: string;
    authors: string;
    year: number;
    venue: string;
    doi: string;
    note: string;
  }>;
  limitations: string[];
}

export function getSettings(): Promise<SettingsResponse> {
  return apiRequest("/settings");
}

export function updateSettings(
  settings: Record<string, string>
): Promise<SettingsResponse> {
  return apiRequest("/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ settings }),
  });
}

export function getAbout(): Promise<AboutResponse> {
  return apiRequest("/about");
}

// ---------- Windows Desktop Install Status ----------
export interface InstallStatusResponse {
  application: string;
  publisher: string;
  version: string;
  platform: string;
  running_in_desktop: boolean;
  is_installed: boolean;
  installed_version: string | null;
  can_launch_installed: boolean;
  installer_available: boolean;
  installer_filename: string | null;
  installer_size_mb: number | null;
  data_persistence: string;
  system_requirements: string[];
}

export function getInstallStatus(): Promise<InstallStatusResponse> {
  return apiRequest("/system/install-status");
}

export function getInstallerDownloadUrl(): string {
  return `${API_BASE_URL}/system/installer/download`;
}

export function launchInstalledDesktop(): Promise<{
  ok: boolean;
  already_running?: boolean;
  message: string;
}> {
  return apiRequest("/system/launch-desktop", { method: "POST" });
}

// ---------- Unified Bulk Upload & Batch Processing ----------
export type BulkModuleId =
  | "pdf_intelligence"
  | "dropout_prediction"
  | "academic_prediction";

export interface BulkLimitsResponse {
  max_file_mb: number;
  max_files_per_upload: number;
  max_rows: number;
  max_pdf_pages: number;
  chunk_size: number;
  supported_extensions: string[];
}

export interface BatchCompatibility {
  compatible: boolean;
  mode?: string;
  model_version?: string;
  required_features?: string[];
  present_features?: string[];
  missing_features?: string[];
  message?: string;
}

export interface BatchItem {
  id: number;
  batch_id: number;
  row_index: number;
  record_key: string | null;
  student_code: string | null;
  student_name: string | null;
  raw_data: Record<string, unknown>;
  normalized_data: Record<string, unknown>;
  result: Record<string, unknown> | null;
  status: string;
  error_message: string | null;
  prediction_id: number | null;
  created_at: string;
}

export interface BatchJob {
  id: number;
  batch_uid: string;
  module: BulkModuleId;
  original_filename: string;
  file_format: string;
  model_version: string | null;
  total_records: number;
  valid_records: number;
  processed_records: number;
  succeeded_records: number;
  failed_records: number;
  skipped_records: number;
  progress_pct: number;
  progress_message: string;
  status: string;
  error_summary: string | null;
  created_at: string;
  completed_at: string | null;
  config: {
    source_columns?: string[];
    column_mapping?: Record<string, string>;
    target_fields?: {
      identifier_fields?: string[];
      required_model_fields?: string[];
      all_target_fields?: string[];
    };
    academic_subject?: string;
    academic_feature_set?: string;
    academic_mode?: string;
    compatibility?: BatchCompatibility;
    total_files?: number;
    total_pages?: number;
    failed_files?: Array<{ filename: string; error: string }>;
    warnings?: string[];
  };
  summary: {
    total_files?: number;
    total_pages?: number;
    total_records?: number;
    valid_records?: number;
    needs_review_records?: number;
    duplicate_records?: number;
    failed_records?: number;
    succeeded_records?: number;
    skipped_records?: number;
    missing_fields_count?: number;
    high_risk_students?: number;
    medium_risk_students?: number;
    low_risk_students?: number;
    average_dropout_probability?: number | null;
    performance_categories?: Record<string, number>;
    failed_files?: Array<{ filename: string; error: string }>;
  };
  preview_items?: BatchItem[];
}

export interface BatchItemsPageResponse {
  total: number;
  limit: number;
  offset: number;
  items: BatchItem[];
}

export function getBulkLimits(): Promise<BulkLimitsResponse> {
  return apiRequest("/batches/limits");
}

export function getBulkTemplateUrl(
  templateKey: string,
  format: "csv" | "xlsx" = "csv"
): string {
  return `${API_BASE_URL}/batches/templates/${encodeURIComponent(templateKey)}?format=${format}`;
}

export function stageBulkFiles(
  module: BulkModuleId,
  files: File[],
  options?: {
    useOcr?: boolean;
    academicSubject?: string;
    academicFeatureSet?: string;
  }
): Promise<BatchJob> {
  const form = new FormData();
  for (const file of files) {
    form.append("files", file);
  }
  form.append("use_ocr", String(Boolean(options?.useOcr)));
  form.append("academic_subject", options?.academicSubject ?? "math");
  form.append("academic_feature_set", options?.academicFeatureSet ?? "early");
  return apiRequest(`/batches/${module}/stage`, {
    method: "POST",
    body: form,
  });
}

export function updateBatchMapping(
  batchId: number,
  columnMapping: Record<string, string>,
  academicSubject?: string,
  academicFeatureSet?: string
): Promise<BatchJob> {
  return apiRequest(`/batches/${batchId}/mapping`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      column_mapping: columnMapping,
      academic_subject: academicSubject,
      academic_feature_set: academicFeatureSet,
    }),
  });
}

export function updateBatchItem(
  batchId: number,
  itemId: number,
  updates: Record<string, unknown>
): Promise<BatchItem> {
  return apiRequest(`/batches/${batchId}/items/${itemId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(updates),
  });
}

export function deleteBatchItem(
  batchId: number,
  itemId: number
): Promise<{ deleted: boolean; item_id: number }> {
  return apiRequest(`/batches/${batchId}/items/${itemId}`, {
    method: "DELETE",
  });
}

export function startBatchJob(
  batchId: number,
  options?: {
    selected_item_ids?: number[] | null;
    save_predictions?: boolean;
    create_missing_students?: boolean;
    skip_duplicates?: boolean;
  }
): Promise<BatchJob> {
  return apiRequest(`/batches/${batchId}/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(options ?? {}),
  });
}

export function cancelBatchJob(batchId: number): Promise<BatchJob> {
  return apiRequest(`/batches/${batchId}/cancel`, { method: "POST" });
}

export function retryBatchJob(
  batchId: number,
  options?: {
    save_predictions?: boolean;
    create_missing_students?: boolean;
  }
): Promise<BatchJob> {
  return apiRequest(`/batches/${batchId}/retry`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(options ?? {}),
  });
}

export function getBatchStatus(batchId: number): Promise<BatchJob> {
  return apiRequest(`/batches/${batchId}/status`);
}

export function getBatchDetails(batchId: number): Promise<BatchJob> {
  return apiRequest(`/batches/${batchId}`);
}

export function listBatchItems(
  batchId: number,
  params?: {
    status?: string;
    risk_level?: string;
    search?: string;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  }
): Promise<BatchItemsPageResponse> {
  const sp = new URLSearchParams();
  if (params?.status && params.status !== "all") sp.set("status", params.status);
  if (params?.risk_level && params.risk_level !== "all") sp.set("risk_level", params.risk_level);
  if (params?.search) sp.set("search", params.search);
  if (params?.sort_by) sp.set("sort_by", params.sort_by);
  if (params?.sort_dir) sp.set("sort_dir", params.sort_dir);
  if (params?.limit) sp.set("limit", String(params.limit));
  if (params?.offset !== undefined) sp.set("offset", String(params.offset));
  const q = sp.toString();
  return apiRequest(`/batches/${batchId}/items${q ? `?${q}` : ""}`);
}

export function listBatchHistory(module?: BulkModuleId): Promise<{
  items: BatchJob[];
  total: number;
}> {
  const q = module ? `?module=${encodeURIComponent(module)}` : "";
  return apiRequest(`/batches${q}`);
}

export function getBatchExportUrl(
  batchId: number,
  format: "csv" | "xlsx" | "pdf",
  scope: "all" | "succeeded" | "failed" = "all"
): string {
  return `${API_BASE_URL}/batches/${batchId}/export?format=${format}&scope=${scope}`;
}

export function deleteBatchJob(batchId: number): Promise<{ deleted_id: number; message: string }> {
  return apiRequest(`/batches/${batchId}`, { method: "DELETE" });
}

export { API_BASE_URL };
