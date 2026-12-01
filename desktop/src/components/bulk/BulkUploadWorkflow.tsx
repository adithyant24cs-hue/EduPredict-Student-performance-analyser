import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  FileSpreadsheet,
  FileText,
  Play,
  RotateCw,
  Search,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import Badge from "../ui/Badge";
import Button from "../ui/Button";
import Card from "../ui/Card";
import Input from "../ui/Input";
import Modal from "../ui/Modal";
import Select from "../ui/Select";
import { useToast } from "../../context/ToastContext";
import {
  cancelBatchJob,
  deleteBatchItem,
  getBatchDetails,
  getBatchExportUrl,
  getBatchStatus,
  getBulkLimits,
  getBulkTemplateUrl,
  listBatchItems,
  retryBatchJob,
  stageBulkFiles,
  startBatchJob,
  updateBatchItem,
  updateBatchMapping,
  type BatchItem,
  type BatchJob,
  type BulkLimitsResponse,
  type BulkModuleId,
} from "../../services/api";

interface BulkUploadWorkflowProps {
  module: BulkModuleId;
  inspectBatchId?: number | null;
  onBatchCompleted?: () => void;
}

const STEPS = [
  "Upload",
  "Preview",
  "Map Columns",
  "Validate",
  "Confirm",
  "Process",
  "Results",
];

const STATUS_LEVEL: Record<string, "low" | "medium" | "high" | "neutral"> = {
  valid: "low",
  succeeded: "low",
  imported: "low",
  Low: "low",
  "On Track": "low",
  "On Track (Pass)": "low",
  needs_review: "medium",
  duplicate: "medium",
  Medium: "medium",
  processing: "medium",
  failed: "high",
  High: "high",
  "At Risk": "high",
  skipped: "neutral",
};

export default function BulkUploadWorkflow({
  module,
  inspectBatchId,
  onBatchCompleted,
}: BulkUploadWorkflowProps) {
  const { notify } = useToast();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [limits, setLimits] = useState<BulkLimitsResponse | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [useOcr, setUseOcr] = useState(false);
  const [academicSubject, setAcademicSubject] = useState<"math" | "portuguese">("math");
  const [academicFeatureSet, setAcademicFeatureSet] = useState<"early" | "midterm">("early");

  const [uploading, setUploading] = useState(false);
  const [batch, setBatch] = useState<BatchJob | null>(null);
  const [mappingDraft, setMappingDraft] = useState<Record<string, string>>({});
  const [savingMapping, setSavingMapping] = useState(false);

  const [items, setItems] = useState<BatchItem[]>([]);
  const [itemsTotal, setItemsTotal] = useState(0);
  const [pageOffset, setPageOffset] = useState(0);
  const pageSize = 25;
  const [statusFilter, setStatusFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState("row_index");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [selectedItemIds, setSelectedItemIds] = useState<number[]>([]);

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [savePredictions, setSavePredictions] = useState(true);
  const [createStudents, setCreateStudents] = useState(true);
  const [skipDuplicates, setSkipDuplicates] = useState(true);
  const [starting, setStarting] = useState(false);

  const [detailItem, setDetailItem] = useState<BatchItem | null>(null);
  const [editItem, setEditItem] = useState<BatchItem | null>(null);
  const [editStudentCode, setEditStudentCode] = useState("");
  const [editStudentName, setEditStudentName] = useState("");
  const [editFieldsJson, setEditFieldsJson] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  useEffect(() => {
    void getBulkLimits()
      .then(setLimits)
      .catch(() => {});
  }, []);

  const fetchItemsPage = useCallback(
    async (batchId: number, offset = pageOffset) => {
      try {
        const res = await listBatchItems(batchId, {
          status: statusFilter,
          risk_level: riskFilter,
          search: searchQuery,
          sort_by: sortBy,
          sort_dir: sortDir,
          limit: pageSize,
          offset,
        });
        setItems(res.items);
        setItemsTotal(res.total);
      } catch {
        // Ignore transient poll errors
      }
    },
    [pageOffset, riskFilter, searchQuery, sortBy, sortDir, statusFilter]
  );

  // Load external batch inspection if clicked from Batch History
  useEffect(() => {
    if (!inspectBatchId) return;
    void (async () => {
      try {
        const job = await getBatchDetails(inspectBatchId);
        setBatch(job);
        setMappingDraft(job.config.column_mapping ?? {});
        setPageOffset(0);
        await fetchItemsPage(job.id, 0);
      } catch (err) {
        notify(err instanceof Error ? err.message : "Unable to load batch.", "error");
      }
    })();
  }, [inspectBatchId, fetchItemsPage, notify]);

  // Refresh table whenever filters/pagination change
  useEffect(() => {
    if (!batch?.id) return;
    void fetchItemsPage(batch.id, pageOffset);
  }, [batch?.id, fetchItemsPage, pageOffset]);

  // Live progress polling while job is processing
  useEffect(() => {
    if (!batch?.id || batch.status !== "processing") return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await getBatchStatus(batch.id);
        setBatch(updated);
        if (updated.status !== "processing") {
          window.clearInterval(timer);
          await fetchItemsPage(updated.id, 0);
          onBatchCompleted?.();
          notify(
            `Batch #${updated.id} finished: ${updated.succeeded_records} succeeded, ${updated.failed_records} failed.`,
            updated.failed_records > 0 ? "warning" : "success"
          );
        }
      } catch {
        // Retry next tick
      }
    }, 600);
    return () => window.clearInterval(timer);
  }, [batch?.id, batch?.status, fetchItemsPage, notify, onBatchCompleted]);

  const currentStepIdx = !batch
    ? 0
    : batch.status === "processing"
    ? 5
    : ["completed", "completed_with_errors", "cancelled", "failed"].includes(batch.status) &&
      batch.processed_records > 0
    ? 6
    : batch.config.compatibility?.compatible
    ? 3
    : 2;

  const appendFiles = (incoming: FileList | null) => {
    if (!incoming?.length) return;
    const next = [...selectedFiles];
    for (let i = 0; i < incoming.length; i += 1) {
      const f = incoming[i];
      if (!next.some((x) => x.name === f.name && x.size === f.size)) {
        next.push(f);
      }
    }
    setSelectedFiles(next);
  };

  const handleStageUpload = async () => {
    if (!selectedFiles.length) {
      notify("Select one or more PDF, Excel, or CSV files first.", "warning");
      return;
    }
    setUploading(true);
    try {
      const job = await stageBulkFiles(module, selectedFiles, {
        useOcr,
        academicSubject,
        academicFeatureSet,
      });
      setBatch(job);
      setMappingDraft(job.config.column_mapping ?? {});
      setSelectedItemIds([]);
      setPageOffset(0);
      await fetchItemsPage(job.id, 0);
      notify(
        `Staged ${job.total_records} record(s) from ${job.summary.total_files ?? selectedFiles.length} file(s).`,
        job.failed_records > 0 ? "warning" : "success"
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed.", "error");
    } finally {
      setUploading(false);
    }
  };

  const handleApplyMapping = async () => {
    if (!batch) return;
    setSavingMapping(true);
    try {
      const updated = await updateBatchMapping(
        batch.id,
        mappingDraft,
        academicSubject,
        academicFeatureSet
      );
      setBatch(updated);
      await fetchItemsPage(updated.id, 0);
      notify("Column mapping applied and records re-validated.", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update mapping.", "error");
    } finally {
      setSavingMapping(false);
    }
  };

  const handleStartProcessing = async (onlySelected = false) => {
    if (!batch) return;
    setConfirmOpen(false);
    setStarting(true);
    try {
      const updated = await startBatchJob(batch.id, {
        selected_item_ids: onlySelected && selectedItemIds.length > 0 ? selectedItemIds : null,
        save_predictions: savePredictions,
        create_missing_students: createStudents,
        skip_duplicates: skipDuplicates,
      });
      setBatch(updated);
      if (updated.status !== "processing") {
        await fetchItemsPage(updated.id, 0);
        onBatchCompleted?.();
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not start batch job.", "error");
    } finally {
      setStarting(false);
    }
  };

  const handleCancel = async () => {
    if (!batch) return;
    try {
      const updated = await cancelBatchJob(batch.id);
      setBatch(updated);
      notify("Cancellation requested — stopping after current chunk.", "warning");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Cancel failed.", "error");
    }
  };

  const handleRetryFailed = async () => {
    if (!batch) return;
    try {
      const updated = await retryBatchJob(batch.id, {
        save_predictions: savePredictions,
        create_missing_students: createStudents,
      });
      setBatch(updated);
      notify("Retrying failed records (already-succeeded items skipped).", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Retry failed.", "error");
    }
  };

  const openEditDialog = (item: BatchItem) => {
    setEditItem(item);
    setEditStudentCode(item.student_code ?? "");
    setEditStudentName(item.student_name ?? "");
    const rawEditable = { ...item.raw_data };
    delete rawEditable._file_error;
    setEditFieldsJson(JSON.stringify(rawEditable, null, 2));
  };

  const handleSaveEdit = async () => {
    if (!batch || !editItem) return;
    setSavingEdit(true);
    try {
      let parsed: Record<string, unknown> = {};
      try {
        parsed = JSON.parse(editFieldsJson || "{}");
      } catch {
        notify("Edited JSON fields contain a syntax error.", "error");
        setSavingEdit(false);
        return;
      }
      const updates: Record<string, unknown> = {
        fields: {
          ...parsed,
          student_id: editStudentCode || null,
          student_name: editStudentName || null,
        },
        info: {
          ...((parsed.info as Record<string, unknown>) || {}),
          student_id: editStudentCode || null,
          student_name: editStudentName || null,
        },
      };
      if (Array.isArray(parsed.subjects)) {
        updates.subjects = parsed.subjects;
      }
      await updateBatchItem(batch.id, editItem.id, updates);
      const refreshed = await getBatchDetails(batch.id);
      setBatch(refreshed);
      await fetchItemsPage(batch.id, pageOffset);
      setEditItem(null);
      notify("Record updated and re-validated.", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save edits.", "error");
    } finally {
      setSavingEdit(false);
    }
  };

  const handleRemoveItem = async (item: BatchItem) => {
    if (!batch) return;
    try {
      await deleteBatchItem(batch.id, item.id);
      const refreshed = await getBatchDetails(batch.id);
      setBatch(refreshed);
      setSelectedItemIds((prev) => prev.filter((id) => id !== item.id));
      await fetchItemsPage(batch.id, pageOffset);
      notify(`Removed row #${item.row_index} from batch.`, "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Remove failed.", "error");
    }
  };

  const templateKey =
    module === "academic_prediction"
      ? `academic_prediction_${academicFeatureSet}`
      : module;

  const targetFields = batch?.config.target_fields?.all_target_fields ?? [];
  const sourceColumns = batch?.config.source_columns ?? [];
  const compat = batch?.config.compatibility;

  const actionVerb = module === "pdf_intelligence" ? "Import Validated Records" : "Run Batch Analysis";

  return (
    <div className="space-y-5">
      {/* Guided 7-step progress indicator */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          {STEPS.map((step, idx) => {
            const active = idx === currentStepIdx;
            const done = idx < currentStepIdx;
            return (
              <div key={step} className="flex items-center gap-2 text-xs">
                <span
                  className={`grid h-6 w-6 place-items-center rounded-full text-[11px] font-bold ${
                    done
                      ? "bg-[var(--success)] text-white"
                      : active
                      ? "bg-[var(--primary)] text-white"
                      : "border border-[var(--border)] bg-[var(--surface-elevated)] text-[var(--text-muted)]"
                  }`}
                >
                  {idx + 1}
                </span>
                <span
                  className={
                    active
                      ? "font-semibold text-[var(--text-primary)]"
                      : done
                      ? "font-medium text-[var(--text-secondary)]"
                      : "text-[var(--text-muted)]"
                  }
                >
                  {step}
                </span>
                {idx < STEPS.length - 1 && (
                  <span className="hidden text-[var(--border)] md:inline">→</span>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      {/* Step 1: Unified Multi-File Drag-and-Drop Uploader */}
      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Bulk Upload (PDF, Excel &amp; CSV)
            </h2>
            <p className="text-xs text-[var(--text-muted)]">
              Upload one multi-student file or multiple individual student files. Up to{" "}
              {limits?.max_rows?.toLocaleString() ?? "50,000"} rows,{" "}
              {limits?.max_file_mb ?? 50} MB/file,{" "}
              {limits?.max_files_per_upload ?? 50} files per batch — processed strictly locally.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <a
              href={getBulkTemplateUrl(templateKey, "csv")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--primary)]"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 text-[var(--primary)]" />
              CSV Template
            </a>
            <a
              href={getBulkTemplateUrl(templateKey, "xlsx")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--primary)]"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 text-[var(--success)]" />
              Excel Template
            </a>
          </div>
        </div>

        {module === "academic_prediction" && (
          <div className="mb-4 grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                Academic Track (if UCI CSV/Excel)
              </label>
              <Select
                value={academicSubject}
                onChange={(e) => setAcademicSubject(e.target.value as "math" | "portuguese")}
              >
                <option value="math">Mathematics (student-math)</option>
                <option value="portuguese">Portuguese (student-por)</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                Feature Window
              </label>
              <Select
                value={academicFeatureSet}
                onChange={(e) => setAcademicFeatureSet(e.target.value as "early" | "midterm")}
              >
                <option value="early">Early Warning (30 features)</option>
                <option value="midterm">Mid-Term Forecast (32 features with G1 &amp; G2)</option>
              </Select>
            </div>
          </div>
        )}

        <div
          onDragOver={(e: DragEvent<HTMLDivElement>) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e: DragEvent<HTMLDivElement>) => {
            e.preventDefault();
            setDragActive(false);
            appendFiles(e.dataTransfer.files);
          }}
          className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
            dragActive
              ? "border-[var(--primary)] bg-[var(--primary-soft)]"
              : "border-[var(--border)] bg-[var(--background)]"
          }`}
        >
          <Upload className="mb-2 h-7 w-7 text-[var(--primary)]" />
          <p className="text-sm font-semibold text-[var(--text-primary)]">
            Drag &amp; drop PDF, Excel (.xlsx, .xls), or CSV files here
          </p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Supports multi-student PDFs, multiple single-student PDF marksheets, or spreadsheets.
          </p>

          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.xlsx,.xls,.csv"
            className="hidden"
            onChange={(e) => {
              appendFiles(e.target.files);
              e.target.value = "";
            }}
          />

          <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
            <Button variant="secondary" size="sm" onClick={() => fileInputRef.current?.click()}>
              <FileText className="h-4 w-4" />
              Browse Files
            </Button>

            <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
              <input
                type="checkbox"
                checked={useOcr}
                onChange={(e) => setUseOcr(e.target.checked)}
                className="rounded border-[var(--border)]"
              />
              Enable OCR for scanned PDFs
            </label>

            {selectedFiles.length > 0 && (
              <Button size="sm" onClick={() => void handleStageUpload()} disabled={uploading}>
                <Upload className="h-4 w-4" />
                {uploading ? "Validating & Staging..." : `Stage ${selectedFiles.length} File(s)`}
              </Button>
            )}
          </div>
        </div>

        {selectedFiles.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {selectedFiles.map((f, i) => (
              <span
                key={`${f.name}-${i}`}
                className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-2.5 py-1 text-xs"
              >
                <span className="max-w-[200px] truncate font-medium">{f.name}</span>
                <span className="text-[var(--text-muted)]">
                  ({(f.size / 1024).toFixed(1)} KB)
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedFiles((prev) => prev.filter((_, idx) => idx !== i))}
                  aria-label={`Remove ${f.name}`}
                  className="text-[var(--text-muted)] hover:text-[var(--danger)]"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
      </Card>

      {/* Staged / Running / Completed Batch View */}
      {batch && (
        <>
          {/* Summary KPI Strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <Card>
              <p className="text-[11px] text-[var(--text-muted)]">Files / Pages</p>
              <p className="tabular-nums mt-1 text-xl font-bold">
                {batch.summary.total_files ?? 1} / {batch.summary.total_pages ?? 0}p
              </p>
            </Card>
            <Card>
              <p className="text-[11px] text-[var(--text-muted)]">Total Students</p>
              <p className="tabular-nums mt-1 text-xl font-bold">{batch.total_records}</p>
            </Card>
            <Card>
              <p className="text-[11px] text-[var(--text-muted)]">Valid / Ready</p>
              <p className="tabular-nums mt-1 text-xl font-bold text-[var(--success)]">
                {batch.summary.valid_records ?? batch.valid_records}
              </p>
            </Card>
            <Card>
              <p className="text-[11px] text-[var(--text-muted)]">Review / Duplicates</p>
              <p className="tabular-nums mt-1 text-xl font-bold text-[var(--warning)]">
                {(batch.summary.needs_review_records ?? 0) + (batch.summary.duplicate_records ?? 0)}
              </p>
            </Card>
            <Card>
              <p className="text-[11px] text-[var(--text-muted)]">Succeeded</p>
              <p className="tabular-nums mt-1 text-xl font-bold text-[var(--primary)]">
                {batch.succeeded_records}
              </p>
            </Card>
            <Card>
              <p className="text-[11px] text-[var(--text-muted)]">Failed Records</p>
              <p className="tabular-nums mt-1 text-xl font-bold text-[var(--danger)]">
                {batch.failed_records}
              </p>
            </Card>
          </div>

          {/* Dropout / Academic specific aggregate cards */}
          {module === "dropout_prediction" && batch.succeeded_records > 0 && (
            <div className="grid gap-3 sm:grid-cols-4">
              <Card>
                <p className="text-[11px] text-[var(--text-muted)]">High Risk Students</p>
                <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--danger)]">
                  {batch.summary.high_risk_students ?? 0}
                </p>
              </Card>
              <Card>
                <p className="text-[11px] text-[var(--text-muted)]">Medium Risk Students</p>
                <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--warning)]">
                  {batch.summary.medium_risk_students ?? 0}
                </p>
              </Card>
              <Card>
                <p className="text-[11px] text-[var(--text-muted)]">Low Risk Students</p>
                <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--success)]">
                  {batch.summary.low_risk_students ?? 0}
                </p>
              </Card>
              <Card>
                <p className="text-[11px] text-[var(--text-muted)]">Avg Dropout Probability</p>
                <p className="tabular-nums mt-1 text-2xl font-bold">
                  {batch.summary.average_dropout_probability !== null &&
                  batch.summary.average_dropout_probability !== undefined
                    ? `${(batch.summary.average_dropout_probability * 100).toFixed(1)}%`
                    : "—"}
                </p>
              </Card>
            </div>
          )}

          {/* Compatibility Alert & Warnings */}
          {compat && (
            <div
              className={`flex items-start gap-3 rounded-xl border p-4 text-xs ${
                compat.compatible
                  ? "border-[var(--success)]/40 bg-[var(--success-soft)] text-[var(--text-primary)]"
                  : "border-[var(--danger)]/40 bg-[var(--danger-soft)] text-[var(--text-primary)]"
              }`}
            >
              {compat.compatible ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" />
              ) : (
                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--danger)]" />
              )}
              <div>
                <p className="font-semibold">
                  {compat.compatible
                    ? `Schema Verified (${compat.model_version || batch.model_version})`
                    : "Schema Compatibility Blocked"}
                </p>
                <p className="mt-0.5 text-[var(--text-secondary)]">{compat.message}</p>
                {compat.missing_features && compat.missing_features.length > 0 && !compat.compatible && (
                  <p className="mt-1 text-[var(--danger)]">
                    Missing features: {compat.missing_features.join(", ")}
                  </p>
                )}
              </div>
            </div>
          )}

          {(batch.summary.failed_files?.length ?? 0) > 0 && (
            <div className="rounded-xl border border-[var(--danger)]/40 bg-[var(--danger-soft)] p-3 text-xs">
              <p className="font-semibold text-[var(--danger)]">File-Level Errors Detected:</p>
              <ul className="mt-1 list-disc pl-5">
                {batch.summary.failed_files?.map((ff, i) => (
                  <li key={i}>
                    <strong>{ff.filename}:</strong> {ff.error}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Column Mapping Interface (for CSV / Excel or custom columns) */}
          {sourceColumns.length > 0 && batch.status === "staged" && (
            <Card>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                    Column Mapping ({sourceColumns.length} detected column(s))
                  </h3>
                  <p className="text-xs text-[var(--text-muted)]">
                    Auto-matched fields are pre-selected. Adjust any mismatched columns before running the batch.
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => void handleApplyMapping()}
                  disabled={savingMapping}
                >
                  {savingMapping ? "Re-validating..." : "Apply Mapping & Re-validate"}
                </Button>
              </div>
              <div className="grid max-h-64 gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
                {targetFields.map((tf) => (
                  <div key={tf} className="rounded-lg border border-[var(--border)] bg-[var(--background)] p-2">
                    <label className="mb-1 block text-[11px] font-semibold text-[var(--text-secondary)]">
                      {tf}
                    </label>
                    <Select
                      value={mappingDraft[tf] ?? ""}
                      onChange={(e) =>
                        setMappingDraft((prev) => ({ ...prev, [tf]: e.target.value }))
                      }
                    >
                      <option value="">(Unmapped)</option>
                      {sourceColumns.map((sc) => (
                        <option key={sc} value={sc}>
                          {sc}
                        </option>
                      ))}
                    </Select>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Live Progress Bar & Action Controls */}
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="min-w-[240px] flex-1">
                <div className="mb-1.5 flex items-center justify-between text-xs">
                  <span className="font-semibold text-[var(--text-primary)]">
                    Batch #{batch.id} — {batch.progress_message}
                  </span>
                  <span className="tabular-nums font-bold text-[var(--primary)]">
                    {batch.progress_pct.toFixed(1)}%
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-[var(--surface-elevated)]">
                  <div
                    className="h-full bg-[var(--primary)] transition-all duration-300"
                    style={{ width: `${Math.min(100, Math.max(0, batch.progress_pct))}%` }}
                  />
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {batch.status === "processing" ? (
                  <Button size="sm" variant="danger" onClick={() => void handleCancel()}>
                    Cancel Batch
                  </Button>
                ) : (
                  <>
                    <Button
                      size="sm"
                      onClick={() => setConfirmOpen(true)}
                      disabled={starting || !compat?.compatible || batch.total_records === 0}
                    >
                      <Play className="h-3.5 w-3.5" />
                      {selectedItemIds.length > 0
                        ? `Process Selected (${selectedItemIds.length})`
                        : actionVerb}
                    </Button>
                    {batch.failed_records > 0 && batch.processed_records > 0 && (
                      <Button size="sm" variant="secondary" onClick={() => void handleRetryFailed()}>
                        <RotateCw className="h-3.5 w-3.5" />
                        Retry Failed ({batch.failed_records})
                      </Button>
                    )}
                  </>
                )}

                <a
                  href={getBatchExportUrl(batch.id, "csv", "all")}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-elevated)]"
                >
                  <Download className="h-3.5 w-3.5" />
                  CSV
                </a>
                <a
                  href={getBatchExportUrl(batch.id, "xlsx", "all")}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-elevated)]"
                >
                  Excel
                </a>
                <a
                  href={getBatchExportUrl(batch.id, "pdf", "all")}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-elevated)]"
                >
                  PDF Report
                </a>
                {batch.failed_records > 0 && (
                  <a
                    href={getBatchExportUrl(batch.id, "csv", "failed")}
                    className="inline-flex items-center gap-1 rounded-lg border border-[var(--danger)]/40 bg-[var(--danger-soft)] px-2.5 py-1.5 text-xs font-medium text-[var(--danger)]"
                  >
                    Failed Report
                  </a>
                )}
              </div>
            </div>
          </Card>

          {/* Search, Filter, Sort & Paginated Student Table */}
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative w-56">
                  <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
                  <Input
                    value={searchQuery}
                    onChange={(e) => {
                      setSearchQuery(e.target.value);
                      setPageOffset(0);
                    }}
                    placeholder="Search ID, name, or error..."
                    className="pl-8 text-xs"
                  />
                </div>
                <Select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPageOffset(0);
                  }}
                >
                  <option value="all">All Statuses</option>
                  <option value="valid">Valid / Ready</option>
                  <option value="needs_review">Needs Review</option>
                  <option value="duplicate">Duplicate</option>
                  <option value="succeeded">Succeeded</option>
                  <option value="imported">Imported</option>
                  <option value="failed">Failed</option>
                  <option value="skipped">Skipped</option>
                </Select>
                {module === "dropout_prediction" && (
                  <Select
                    value={riskFilter}
                    onChange={(e) => {
                      setRiskFilter(e.target.value);
                      setPageOffset(0);
                    }}
                  >
                    <option value="all">All Risk Levels</option>
                    <option value="High">High Risk</option>
                    <option value="Medium">Medium Risk</option>
                    <option value="Low">Low Risk</option>
                  </Select>
                )}
                <Select
                  value={`${sortBy}:${sortDir}`}
                  onChange={(e) => {
                    const [col, dir] = e.target.value.split(":");
                    setSortBy(col);
                    setSortDir((dir as "asc" | "desc") || "asc");
                  }}
                >
                  <option value="row_index:asc">Row # (Asc)</option>
                  <option value="student_name:asc">Name (A-Z)</option>
                  <option value="student_code:asc">Student ID (Asc)</option>
                  <option value="status:asc">Status</option>
                </Select>
              </div>
              <p className="text-xs text-[var(--text-muted)]">
                Showing {items.length} of {itemsTotal.toLocaleString()} record(s)
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border)] text-[var(--text-muted)]">
                  <tr>
                    <th className="py-2 pr-2">
                      <input
                        type="checkbox"
                        aria-label="Select visible rows"
                        checked={items.length > 0 && items.every((i) => selectedItemIds.includes(i.id))}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setSelectedItemIds((prev) =>
                              Array.from(new Set([...prev, ...items.map((i) => i.id)]))
                            );
                          } else {
                            const visible = new Set(items.map((i) => i.id));
                            setSelectedItemIds((prev) => prev.filter((id) => !visible.has(id)));
                          }
                        }}
                      />
                    </th>
                    <th className="py-2 pr-2">Row</th>
                    <th className="py-2 pr-3">Student ID</th>
                    <th className="py-2 pr-3">Student Name</th>
                    {module === "dropout_prediction" && (
                      <>
                        <th className="py-2 pr-3">Dropout Prob</th>
                        <th className="py-2 pr-3">Risk Level</th>
                      </>
                    )}
                    {module === "academic_prediction" && (
                      <>
                        <th className="py-2 pr-3">Current % / G3 Forecast</th>
                        <th className="py-2 pr-3">Category</th>
                      </>
                    )}
                    {module === "pdf_intelligence" && (
                      <>
                        <th className="py-2 pr-3">Semester / Subjects</th>
                        <th className="py-2 pr-3">SGPA / %</th>
                      </>
                    )}
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Validation / Error</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {items.map((it) => {
                    const res = it.result ?? {};
                    const norm = it.normalized_data ?? {};
                    const info = (norm.info as Record<string, unknown>) ?? {};
                    const subjs = (norm.subjects as Array<unknown>) ?? [];
                    return (
                      <tr key={it.id} className="hover:bg-[var(--surface-elevated)]/60">
                        <td className="py-2 pr-2">
                          <input
                            type="checkbox"
                            checked={selectedItemIds.includes(it.id)}
                            onChange={(e) => {
                              setSelectedItemIds((prev) =>
                                e.target.checked
                                  ? [...prev, it.id]
                                  : prev.filter((id) => id !== it.id)
                              );
                            }}
                          />
                        </td>
                        <td className="tabular-nums py-2 pr-2 text-[var(--text-muted)]">
                          {it.row_index}
                        </td>
                        <td className="py-2 pr-3 font-mono">{it.student_code || "—"}</td>
                        <td className="py-2 pr-3 font-medium">{it.student_name || "—"}</td>

                        {module === "dropout_prediction" && (
                          <>
                            <td className="tabular-nums py-2 pr-3 font-semibold">
                              {res.dropout_probability !== undefined
                                ? `${(Number(res.dropout_probability) * 100).toFixed(2)}%`
                                : "—"}
                            </td>
                            <td className="py-2 pr-3">
                              {res.risk_level ? (
                                <Badge
                                  label={String(res.risk_level)}
                                  level={STATUS_LEVEL[String(res.risk_level)] ?? "neutral"}
                                />
                              ) : (
                                "—"
                              )}
                            </td>
                          </>
                        )}

                        {module === "academic_prediction" && (
                          <>
                            <td className="tabular-nums py-2 pr-3 font-semibold">
                              {res.predicted_g3 !== undefined && res.predicted_g3 !== null
                                ? `${res.predicted_g3} / 20`
                                : res.current_percentage !== undefined
                                ? `${res.current_percentage}% (${res.grade ?? ""})`
                                : "—"}
                            </td>
                            <td className="py-2 pr-3">
                              {res.performance_category ? (
                                <Badge
                                  label={String(res.performance_category)}
                                  level={STATUS_LEVEL[String(res.status ?? "")] ?? "neutral"}
                                />
                              ) : (
                                "—"
                              )}
                            </td>
                          </>
                        )}

                        {module === "pdf_intelligence" && (
                          <>
                            <td className="py-2 pr-3">
                              Sem {String(info.semester ?? "—")} · {subjs.length} subject(s)
                            </td>
                            <td className="tabular-nums py-2 pr-3">
                              {info.sgpa !== null && info.sgpa !== undefined
                                ? `SGPA ${info.sgpa}`
                                : info.percentage !== null && info.percentage !== undefined
                                ? `${info.percentage}%`
                                : "—"}
                            </td>
                          </>
                        )}

                        <td className="py-2 pr-3">
                          <Badge
                            label={it.status.replace(/_/g, " ")}
                            level={STATUS_LEVEL[it.status] ?? "neutral"}
                          />
                        </td>
                        <td className="max-w-xs py-2 pr-3 text-[11px] text-[var(--text-secondary)]">
                          {it.error_message || "Ready"}
                        </td>
                        <td className="py-2 text-right">
                          <div className="flex justify-end gap-1">
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => setDetailItem(it)}
                              title="Inspect student detail"
                            >
                              <Eye className="h-3.5 w-3.5" />
                            </Button>
                            {batch.status !== "processing" && (
                              <>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => openEditDialog(it)}
                                  title="Edit record"
                                >
                                  <Edit3 className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => void handleRemoveItem(it)}
                                  title="Remove from batch"
                                >
                                  <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />
                                </Button>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {itemsTotal > pageSize && (
              <div className="mt-4 flex items-center justify-between text-xs">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={pageOffset === 0}
                  onClick={() => setPageOffset((p) => Math.max(0, p - pageSize))}
                >
                  Previous
                </Button>
                <span className="text-[var(--text-muted)]">
                  Page {Math.floor(pageOffset / pageSize) + 1} of{" "}
                  {Math.ceil(itemsTotal / pageSize)}
                </span>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={pageOffset + pageSize >= itemsTotal}
                  onClick={() => setPageOffset((p) => p + pageSize)}
                >
                  Next
                </Button>
              </div>
            )}
          </Card>
        </>
      )}

      {/* Confirm Processing Modal */}
      <Modal
        open={confirmOpen}
        title={`Confirm ${actionVerb}`}
        onClose={() => setConfirmOpen(false)}
        maxWidthClass="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-sm text-[var(--text-secondary)]">
            Process{" "}
            {selectedItemIds.length > 0 ? selectedItemIds.length : batch?.valid_records ?? 0}{" "}
            record(s) in batch #{batch?.id ?? ""}?
          </p>
          <div className="space-y-2 text-xs text-[var(--text-secondary)]">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={skipDuplicates}
                onChange={(e) => setSkipDuplicates(e.target.checked)}
              />
              Skip duplicate student records automatically
            </label>
            {module !== "pdf_intelligence" && (
              <>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={savePredictions}
                    onChange={(e) => setSavePredictions(e.target.checked)}
                  />
                  Save successful predictions to Student History
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={createStudents}
                    onChange={(e) => setCreateStudents(e.target.checked)}
                  />
                  Register unrecognized Student IDs in SQLite automatically
                </label>
              </>
            )}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={() => void handleStartProcessing(selectedItemIds.length > 0)}
              disabled={starting}
            >
              {actionVerb}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Student-Level Detail Modal */}
      <Modal
        open={Boolean(detailItem)}
        title={`Student Record #${detailItem?.row_index ?? ""} — ${detailItem?.student_name || detailItem?.student_code || "Details"}`}
        onClose={() => setDetailItem(null)}
        maxWidthClass="max-w-2xl"
      >
        {detailItem && (
          <div className="space-y-4 text-xs">
            <div className="grid gap-2 sm:grid-cols-3">
              <div>
                <p className="text-[var(--text-muted)]">Student ID</p>
                <p className="font-mono font-semibold">{detailItem.student_code || "—"}</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Student Name</p>
                <p className="font-semibold">{detailItem.student_name || "—"}</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Status</p>
                <Badge
                  label={detailItem.status}
                  level={STATUS_LEVEL[detailItem.status] ?? "neutral"}
                />
              </div>
            </div>

            {detailItem.error_message && (
              <div className="flex items-start gap-2 rounded-lg border border-[var(--warning)]/40 bg-[var(--warning-soft)] p-3">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" />
                <span>{detailItem.error_message}</span>
              </div>
            )}

            {detailItem.result && (
              <div className="space-y-2 rounded-lg border border-[var(--border)] bg-[var(--background)] p-3">
                <p className="font-semibold text-[var(--text-primary)]">Analysis Result</p>
                <pre className="max-h-60 overflow-auto text-[11px] text-[var(--text-secondary)]">
                  {JSON.stringify(detailItem.result, null, 2)}
                </pre>
              </div>
            )}

            {Array.isArray(detailItem.normalized_data?.subjects) && (
              <div className="space-y-2">
                <p className="font-semibold text-[var(--text-primary)]">Extracted Subjects</p>
                <pre className="max-h-52 overflow-auto rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 text-[11px] text-[var(--text-secondary)]">
                  {JSON.stringify(detailItem.normalized_data.subjects, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Inline Edit Staged Record Modal */}
      <Modal
        open={Boolean(editItem)}
        title={`Edit Staged Record #${editItem?.row_index ?? ""}`}
        onClose={() => setEditItem(null)}
        maxWidthClass="max-w-xl"
      >
        <div className="space-y-3 text-xs">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold">Student ID</label>
              <Input
                value={editStudentCode}
                onChange={(e) => setEditStudentCode(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block font-semibold">Student Name</label>
              <Input
                value={editStudentName}
                onChange={(e) => setEditStudentName(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block font-semibold">
              Record / Subject Payload (JSON)
            </label>
            <textarea
              value={editFieldsJson}
              onChange={(e) => setEditFieldsJson(e.target.value)}
              rows={10}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--background)] p-2 font-mono text-[11px] text-[var(--text-primary)]"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" size="sm" onClick={() => setEditItem(null)}>
              Cancel
            </Button>
            <Button size="sm" onClick={() => void handleSaveEdit()} disabled={savingEdit}>
              {savingEdit ? "Saving..." : "Save & Re-validate"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
