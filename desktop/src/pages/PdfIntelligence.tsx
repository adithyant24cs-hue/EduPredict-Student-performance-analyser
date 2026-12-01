import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
  Plus,
  ShieldAlert,
  Trash2,
  Upload,
} from "lucide-react";
import Badge from "../components/ui/Badge";
import BatchHistoryPanel from "../components/bulk/BatchHistoryPanel";
import BulkUploadWorkflow from "../components/bulk/BulkUploadWorkflow";
import ModuleModeTabs, { type ModuleTab } from "../components/bulk/ModuleModeTabs";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import Input from "../components/ui/Input";
import Select from "../components/ui/Select";
import { useToast } from "../context/ToastContext";
import {
  analyzePdf,
  batchPredictPdf,
  deleteUploadedDocument,
  getPdfAnalysisReportUrl,
  getStudents,
  getUploadedDocuments,
  importPdfData,
  validatePdfData,
  type PdfAnalysisResponse,
  type PdfQualityIssue,
  type Student,
  type UploadedDocumentItem,
} from "../services/api";
import type { PageId } from "../types/navigation";

const INFO_FIELD_CONFIG: Array<{ key: string; label: string; type: "text" | "number" }> = [
  { key: "student_name", label: "Student Name", type: "text" },
  { key: "student_id", label: "Student ID / USN", type: "text" },
  { key: "course", label: "Course / Department", type: "text" },
  { key: "semester", label: "Semester", type: "number" },
  { key: "academic_year", label: "Academic Year", type: "text" },
  { key: "sgpa", label: "SGPA", type: "number" },
  { key: "cgpa", label: "CGPA", type: "number" },
  { key: "percentage", label: "Overall %", type: "number" },
  { key: "attendance", label: "Attendance (%)", type: "number" },
  { key: "backlogs", label: "Backlogs", type: "number" },
];

export default function PdfIntelligence({
  onNavigate,
}: {
  onNavigate?: (page: PageId, studentId?: number) => void;
}) {
  const { notify } = useToast();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [dragActive, setDragActive] = useState(false);
  const [useOcr, setUseOcr] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<PdfAnalysisResponse | null>(null);

  const [info, setInfo] = useState<Record<string, string | number | null>>({});
  const [subjects, setSubjects] = useState<Array<Record<string, string | number | null>>>([]);
  const [issues, setIssues] = useState<PdfQualityIssue[]>([]);

  const [students, setStudents] = useState<Student[]>([]);
  const [importMode, setImportMode] = useState<"existing" | "new">("new");
  const [selectedStudentId, setSelectedStudentId] = useState<string>("");
  const [importing, setImporting] = useState(false);

  const [documents, setDocuments] = useState<UploadedDocumentItem[]>([]);
  const [deleteTarget, setDeleteTarget] = useState<UploadedDocumentItem | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [batchCheckMsg, setBatchCheckMsg] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<ModuleTab>("individual");
  const [inspectBatchId, setInspectBatchId] = useState<number | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);

  const loadHistory = useCallback(async () => {
    try {
      const [docsRes, stRes] = await Promise.all([
        getUploadedDocuments(),
        getStudents({ limit: 200 }),
      ]);
      setDocuments(docsRes.items);
      setStudents(stRes.items);
    } catch {
      // Handled gracefully
    }
  }, []);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleFile = async (file: File) => {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      notify("Only .pdf files are accepted.", "error");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      notify("PDF exceeds the 10 MB upload limit.", "error");
      return;
    }

    setAnalyzing(true);
    try {
      const res = await analyzePdf(file, useOcr);
      setAnalysis(res);
      setInfo(res.info ?? {});
      setSubjects(res.subjects ?? []);
      setIssues(res.quality_report?.issues ?? []);
      if (res.ok) {
        notify(`Extracted ${res.subjects?.length ?? 0} subject row(s) from ${file.name}.`, "success");
      } else {
        notify(res.errors?.[0] || "PDF extraction could not read this file.", "error");
      }
      await loadHistory();
    } catch (err) {
      notify(err instanceof Error ? err.message : "PDF upload failed.", "error");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void handleFile(file);
  };

  const handleRevalidate = async () => {
    try {
      const res = await validatePdfData(info, subjects);
      setIssues(res.issues);
      if (res.ok) {
        notify("Validation passed with no blocking errors.", "success");
      } else {
        notify(`Found ${res.error_count} error(s) to fix before importing.`, "warning");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Validation failed.", "error");
    }
  };

  const handleConfirmImport = async () => {
    setImporting(true);
    try {
      const res = await importPdfData({
        document_id: analysis?.document_id,
        target_student_db_id:
          importMode === "existing" && selectedStudentId ? Number(selectedStudentId) : null,
        create_new_student: importMode === "new",
        info,
        subjects,
      });
      notify(
        `Imported ${res.imported_count} record(s) for ${res.student.student_name}.`,
        "success"
      );
      await loadHistory();
      if (onNavigate) {
        onNavigate("analytics", res.student.id);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Import failed.", "error");
    } finally {
      setImporting(false);
    }
  };

  const handleDeleteDoc = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteUploadedDocument(deleteTarget.id);
      notify(`Deleted uploaded document ${deleteTarget.filename}.`, "success");
      setDeleteTarget(null);
      await loadHistory();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Delete failed.", "error");
    } finally {
      setDeleting(false);
    }
  };

  const updateSubjectCell = (idx: number, key: string, value: string) => {
    setSubjects((prev) =>
      prev.map((row, i) => {
        if (i !== idx) return row;
        if (key === "Semester" || key === "Marks Obtained" || key === "Max Marks") {
          return { ...row, [key]: value.trim() === "" ? null : Number(value) };
        }
        return { ...row, [key]: value };
      })
    );
  };

  const addEmptySubjectRow = () => {
    setSubjects((prev) => [
      ...prev,
      {
        Semester: info.semester ?? 1,
        Code: "",
        Subject: "",
        "Marks Obtained": null,
        "Max Marks": 100,
        Grade: "",
        Result: "",
        Check: "Added manually",
      },
    ]);
  };

  const removeSubjectRow = (idx: number) => {
    setSubjects((prev) => prev.filter((_, i) => i !== idx));
  };

  const qr = analysis?.quality_report;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            PDF Intelligence
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Upload single marksheets or multi-student PDF, Excel, and CSV batches, review extracted
            records, and import validated data into SQLite.
          </p>
        </div>
        <ModuleModeTabs
          activeTab={activeTab}
          onChange={setActiveTab}
          individualLabel="Individual PDF"
          bulkLabel="Bulk PDF / Excel / CSV"
        />
      </header>

      {activeTab === "bulk" && (
        <BulkUploadWorkflow
          module="pdf_intelligence"
          inspectBatchId={inspectBatchId}
          onBatchCompleted={() => {
            setHistoryRefresh((n) => n + 1);
            void loadHistory();
          }}
        />
      )}

      {activeTab === "history" && (
        <BatchHistoryPanel
          module="pdf_intelligence"
          refreshTrigger={historyRefresh}
          onInspectBatch={(id) => {
            setInspectBatchId(id);
            setActiveTab("bulk");
          }}
        />
      )}

      {activeTab === "individual" && (
        <>
          {/* Upload Dropzone */}
      <Card>
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
            dragActive
              ? "border-[var(--primary)] bg-[var(--primary-soft)]"
              : "border-[var(--border)] bg-[var(--background)]"
          }`}
        >
          <div className="mb-3 grid h-12 w-12 place-items-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]">
            <Upload className="h-6 w-6" />
          </div>
          <p className="text-base font-semibold text-[var(--text-primary)]">
            Drag and drop a student marksheet PDF here
          </p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Validates PDF signature, max 10 MB, max 40 pages. Files stay strictly local.
          </p>

          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleFile(f);
              e.target.value = "";
            }}
          />

          <div className="mt-4 flex flex-wrap items-center justify-center gap-4">
            <Button
              onClick={() => fileInputRef.current?.click()}
              disabled={analyzing}
            >
              <FileText className="h-4 w-4" />
              {analyzing ? "Extracting..." : "Choose PDF File"}
            </Button>

            <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
              <input
                type="checkbox"
                checked={useOcr}
                onChange={(e) => setUseOcr(e.target.checked)}
                className="rounded border-[var(--border)]"
              />
              Enable OCR for scanned PDFs (requires Tesseract)
            </label>
          </div>
        </div>
      </Card>

      {/* Errors if invalid/scanned/corrupt */}
      {analysis && !analysis.ok && (
        <div
          role="alert"
          className="rounded-xl border border-[var(--danger)]/40 bg-[var(--danger-soft)] p-4"
        >
          <p className="font-semibold text-[var(--danger)]">
            Extraction stopped safely
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[var(--text-primary)]">
            {(analysis.errors ?? []).map((err, i) => (
              <li key={i}>{err}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Extraction Workbench */}
      {analysis && analysis.ok && (
        <div className="space-y-6">
          {/* Quality Summary */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <p className="text-xs text-[var(--text-muted)]">Extraction Method</p>
              <p className="mt-1 text-lg font-bold uppercase text-[var(--text-primary)]">
                {analysis.method} ({analysis.pages} pg)
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                OCR available: {analysis.ocr_available ? "Yes" : "No"}
              </p>
            </Card>
            <Card>
              <p className="text-xs text-[var(--text-muted)]">Extracted Subjects</p>
              <p className="tabular-nums mt-1 text-lg font-bold text-[var(--text-primary)]">
                {subjects.length} rows
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Duplicates: {qr?.duplicate_rows_count ?? 0}
              </p>
            </Card>
            <Card>
              <p className="text-xs text-[var(--text-muted)]">Detected Metadata</p>
              <p className="tabular-nums mt-1 text-lg font-bold text-[var(--text-primary)]">
                {qr?.detected_fields_count ?? 0} / 10 fields
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Missing: {qr?.missing_fields_count ?? 0}
              </p>
            </Card>
            <Card>
              <p className="text-xs text-[var(--text-muted)]">Validation Status</p>
              <div className="mt-1 flex items-center gap-2">
                <Badge
                  label={
                    issues.some((i) => i.level === "error")
                      ? "Errors Found"
                      : "Ready to Review"
                  }
                  level={issues.some((i) => i.level === "error") ? "high" : "low"}
                />
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                {issues.length} notice(s)
              </p>
            </Card>
          </div>

          {/* Warnings & Quality Findings */}
          {(analysis.warnings?.length || issues.length > 0) && (
            <Card>
              <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
                <ShieldAlert className="h-4 w-4 text-[var(--warning)]" />
                Data Quality Report & Warnings
              </h2>
              <div className="space-y-1.5 text-xs">
                {(analysis.warnings ?? []).map((w, idx) => (
                  <p key={`w-${idx}`} className="text-[var(--warning)]">
                    • {w}
                  </p>
                ))}
                {issues.map((issue, idx) => (
                  <p
                    key={`i-${idx}`}
                    className={
                      issue.level === "error"
                        ? "font-semibold text-[var(--danger)]"
                        : "text-[var(--text-secondary)]"
                    }
                  >
                    [{issue.level.toUpperCase()}] {issue.message}
                  </p>
                ))}
              </div>
              <p className="mt-3 text-xs text-[var(--text-muted)]">
                {qr?.compatibility_note}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={async () => {
                    const res = await batchPredictPdf(subjects);
                    setBatchCheckMsg(
                      res.ok
                        ? `Batch prediction succeeded for ${res.succeeded}/${res.total} row(s).`
                        : res.error || "Incompatible with 20-feature dropout model."
                    );
                  }}
                >
                  Check Batch Dropout Compatibility
                </Button>
                {batchCheckMsg && (
                  <span className="text-xs text-[var(--text-secondary)]">
                    {batchCheckMsg}
                  </span>
                )}
              </div>
            </Card>
          )}

          {/* Preview + Editable Metadata */}
          <div className="grid gap-6 lg:grid-cols-3">
            <Card>
              <h2 className="mb-3 text-base font-semibold">PDF Page Preview</h2>
              {analysis.previews && analysis.previews.length > 0 ? (
                <div className="space-y-3">
                  {analysis.previews.map((pv) => (
                    <div
                      key={pv.page}
                      className="overflow-hidden rounded-lg border border-[var(--border)] bg-white"
                    >
                      <img
                        src={pv.image_data_url}
                        alt={`PDF page ${pv.page} preview`}
                        className="w-full object-contain"
                      />
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[var(--text-muted)]">
                  Visual preview unavailable for this PDF.
                </p>
              )}
            </Card>

            <Card className="lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold">
                  Review & Edit Student Information
                </h2>
                {analysis.document_id && (
                  <a
                    href={getPdfAnalysisReportUrl(analysis.document_id, "pdf")}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Quality Report PDF
                  </a>
                )}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {INFO_FIELD_CONFIG.map((field) => (
                  <div key={field.key}>
                    <label className="mb-1 block text-xs font-medium text-[var(--text-secondary)]">
                      {field.label}
                    </label>
                    <Input
                      type={field.type}
                      step={field.type === "number" ? "any" : undefined}
                      value={info[field.key] ?? ""}
                      placeholder="Not detected"
                      onChange={(e) => {
                        const raw = e.target.value;
                        setInfo((prev) => ({
                          ...prev,
                          [field.key]:
                            raw.trim() === ""
                              ? null
                              : field.type === "number"
                              ? Number(raw)
                              : raw,
                        }));
                      }}
                    />
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Editable Subject Table */}
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">
                  Extracted Subject Records (Editable Mapping)
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Missing Max Marks remain blank and must be confirmed before importing.
                </p>
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" onClick={addEmptySubjectRow}>
                  <Plus className="h-3.5 w-3.5" />
                  Add Row
                </Button>
                <Button size="sm" variant="secondary" onClick={() => void handleRevalidate()}>
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Validate Edits
                </Button>
              </div>
            </div>

            <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="px-2.5 py-2">Sem</th>
                    <th className="px-2.5 py-2">Subject *</th>
                    <th className="px-2.5 py-2">Marks *</th>
                    <th className="px-2.5 py-2">Max Marks *</th>
                    <th className="px-2.5 py-2">Grade</th>
                    <th className="px-2.5 py-2">Check Note</th>
                    <th className="px-2.5 py-2 text-right">Remove</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {subjects.map((row, idx) => (
                    <tr key={idx}>
                      <td className="w-20 p-1.5">
                        <Input
                          type="number"
                          min={1}
                          max={12}
                          value={row.Semester ?? ""}
                          onChange={(e) => updateSubjectCell(idx, "Semester", e.target.value)}
                        />
                      </td>
                      <td className="min-w-[180px] p-1.5">
                        <Input
                          value={row.Subject ?? ""}
                          onChange={(e) => updateSubjectCell(idx, "Subject", e.target.value)}
                        />
                      </td>
                      <td className="w-24 p-1.5">
                        <Input
                          type="number"
                          step="any"
                          value={row["Marks Obtained"] ?? ""}
                          onChange={(e) =>
                            updateSubjectCell(idx, "Marks Obtained", e.target.value)
                          }
                        />
                      </td>
                      <td className="w-24 p-1.5">
                        <Input
                          type="number"
                          step="any"
                          value={row["Max Marks"] ?? ""}
                          onChange={(e) =>
                            updateSubjectCell(idx, "Max Marks", e.target.value)
                          }
                        />
                      </td>
                      <td className="w-20 p-1.5">
                        <Input
                          value={row.Grade ?? ""}
                          onChange={(e) => updateSubjectCell(idx, "Grade", e.target.value)}
                        />
                      </td>
                      <td className="p-1.5 text-[var(--text-muted)]">
                        {row.Check || "OK"}
                      </td>
                      <td className="p-1.5 text-right">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => removeSubjectRow(idx)}
                          aria-label={`Remove row ${idx + 1}`}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Confirm & Import */}
            <div className="mt-5 flex flex-wrap items-end justify-between gap-4 border-t border-[var(--border)] pt-4">
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name="importMode"
                    checked={importMode === "new"}
                    onChange={() => setImportMode("new")}
                  />
                  Create/match student from extracted Student ID & Name
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name="importMode"
                    checked={importMode === "existing"}
                    onChange={() => setImportMode("existing")}
                  />
                  Import into existing student:
                </label>
                {importMode === "existing" && (
                  <div className="w-64">
                    <Select
                      value={selectedStudentId}
                      onChange={(e) => setSelectedStudentId(e.target.value)}
                    >
                      <option value="">Select student...</option>
                      {students.map((st) => (
                        <option key={st.id} value={st.id}>
                          {st.student_id} — {st.student_name}
                        </option>
                      ))}
                    </Select>
                  </div>
                )}
              </div>

              <Button onClick={() => void handleConfirmImport()} disabled={importing}>
                {importing ? "Importing..." : "Confirm & Import to Database"}
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* Upload History */}
      <Card>
        <h2 className="mb-3 text-base font-semibold">Uploaded PDF History</h2>
        {documents.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">
            No PDF marksheets have been uploaded yet.
          </p>
        ) : (
          <div className="divide-y divide-[var(--border)] text-sm">
            {documents.map((doc) => (
              <div
                key={doc.id}
                className="flex flex-wrap items-center justify-between gap-3 py-2.5"
              >
                <div>
                  <p className="font-medium text-[var(--text-primary)]">{doc.filename}</p>
                  <p className="text-xs text-[var(--text-muted)]">
                    {doc.created_at} · Method: {doc.extraction_method || "none"} ·{" "}
                    {doc.records_extracted} row(s)
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge
                    label={doc.processing_status}
                    level={
                      doc.processing_status === "imported"
                        ? "low"
                        : doc.processing_status === "failed"
                        ? "high"
                        : "info"
                    }
                  />
                  <a
                    href={getPdfAnalysisReportUrl(doc.id, "pdf")}
                    className="rounded-lg border border-[var(--border)] px-2.5 py-1 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  >
                    Report
                  </a>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setDeleteTarget(doc)}
                    aria-label={`Delete ${doc.filename}`}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text-muted)]">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" />
        <span>
          PDF extraction never silently invents missing marks or max marks and never triggers
          predictions from incomplete records.
        </span>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Uploaded Document"
        message={
          deleteTarget
            ? `Remove ${deleteTarget.filename} and its stored file from local storage?`
            : ""
        }
        confirmLabel="Delete File"
        busy={deleting}
        onConfirm={() => void handleDeleteDoc()}
        onCancel={() => setDeleteTarget(null)}
      />
        </>
      )}
    </div>
  );
}
