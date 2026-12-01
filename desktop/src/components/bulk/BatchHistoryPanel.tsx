import { useCallback, useEffect, useState } from "react";
import { Download, Eye, RefreshCw, RotateCw, Trash2 } from "lucide-react";
import Badge from "../ui/Badge";
import Button from "../ui/Button";
import Card from "../ui/Card";
import ConfirmDialog from "../ui/ConfirmDialog";
import EmptyState from "../ui/EmptyState";
import { useToast } from "../../context/ToastContext";
import {
  deleteBatchJob,
  getBatchExportUrl,
  listBatchHistory,
  retryBatchJob,
  type BatchJob,
  type BulkModuleId,
} from "../../services/api";

interface BatchHistoryPanelProps {
  module: BulkModuleId;
  onInspectBatch?: (batchId: number) => void;
  refreshTrigger?: number;
}

const STATUS_BADGE_MAP: Record<string, "low" | "medium" | "high" | "neutral"> = {
  completed: "low",
  imported: "low",
  succeeded: "low",
  processing: "medium",
  staged: "neutral",
  completed_with_errors: "medium",
  cancelled: "neutral",
  failed: "high",
};

export default function BatchHistoryPanel({
  module,
  onInspectBatch,
  refreshTrigger = 0,
}: BatchHistoryPanelProps) {
  const { notify } = useToast();
  const [jobs, setJobs] = useState<BatchJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [deleteTarget, setDeleteTarget] = useState<BatchJob | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    try {
      const res = await listBatchHistory(module);
      setJobs(res.items);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load batch history.", "error");
    } finally {
      setLoading(false);
    }
  }, [module, notify]);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs, refreshTrigger]);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteBatchJob(deleteTarget.id);
      notify(`Deleted batch #${deleteTarget.id}.`, "success");
      setDeleteTarget(null);
      await loadJobs();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete batch.", "error");
    } finally {
      setDeleting(false);
    }
  };

  const handleRetry = async (job: BatchJob) => {
    try {
      await retryBatchJob(job.id);
      notify(`Retrying failed records in batch #${job.id}.`, "info");
      if (onInspectBatch) {
        onInspectBatch(job.id);
      } else {
        await loadJobs();
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Retry failed.", "error");
    }
  };

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            Batch Processing History
          </h2>
          <p className="text-xs text-[var(--text-muted)]">
            Previous bulk uploads for this module. Download results or inspect student-level outcomes anytime.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => void loadJobs()}>
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {loading ? (
        <p className="text-sm text-[var(--text-muted)]">Loading batch history...</p>
      ) : jobs.length === 0 ? (
        <EmptyState
          title="No bulk batches yet"
          description="Use the Bulk Upload tab to upload PDF, Excel, or CSV student files."
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border)] text-[var(--text-muted)]">
              <tr>
                <th className="py-2 pr-3">Batch</th>
                <th className="py-2 pr-3">Source File(s)</th>
                <th className="py-2 pr-3">Model / Mode</th>
                <th className="py-2 pr-3">Records (OK / Fail)</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Created</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-[var(--surface-elevated)]/60">
                  <td className="py-2.5 pr-3 font-mono font-semibold text-[var(--text-primary)]">
                    #{job.id}
                  </td>
                  <td className="py-2.5 pr-3">
                    <p className="font-medium text-[var(--text-primary)]">{job.original_filename}</p>
                    {job.error_summary && (
                      <p className="mt-0.5 max-w-xs truncate text-[11px] text-[var(--danger)]" title={job.error_summary}>
                        {job.error_summary}
                      </p>
                    )}
                  </td>
                  <td className="py-2.5 pr-3 text-[var(--text-secondary)]">
                    {job.model_version || "N/A"}
                  </td>
                  <td className="tabular-nums py-2.5 pr-3">
                    <span className="font-semibold text-[var(--text-primary)]">{job.total_records}</span>{" "}
                    <span className="text-[var(--success)]">({job.succeeded_records} ok</span>
                    {job.failed_records > 0 && (
                      <span className="text-[var(--danger)]"> · {job.failed_records} fail</span>
                    )}
                    <span>)</span>
                  </td>
                  <td className="py-2.5 pr-3">
                    <Badge
                      label={job.status.replace(/_/g, " ")}
                      level={STATUS_BADGE_MAP[job.status] ?? "neutral"}
                    />
                  </td>
                  <td className="py-2.5 pr-3 text-[var(--text-muted)]">{job.created_at}</td>
                  <td className="py-2.5 text-right">
                    <div className="flex flex-wrap justify-end gap-1.5">
                      {onInspectBatch && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => onInspectBatch(job.id)}
                          title="Inspect batch details"
                        >
                          <Eye className="h-3.5 w-3.5" />
                          View
                        </Button>
                      )}
                      {job.failed_records > 0 && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => void handleRetry(job)}
                          title="Retry failed records only"
                        >
                          <RotateCw className="h-3.5 w-3.5" />
                          Retry
                        </Button>
                      )}
                      <a
                        href={getBatchExportUrl(job.id, "csv", "all")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-[11px] font-medium text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)]"
                      >
                        <Download className="h-3 w-3" />
                        CSV
                      </a>
                      <a
                        href={getBatchExportUrl(job.id, "xlsx", "all")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-[11px] font-medium text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)]"
                      >
                        Excel
                      </a>
                      <a
                        href={getBatchExportUrl(job.id, "pdf", "all")}
                        className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-[11px] font-medium text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)]"
                      >
                        PDF
                      </a>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setDeleteTarget(job)}
                        title="Delete batch"
                      >
                        <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Batch History?"
        message={`Remove batch #${deleteTarget?.id ?? ""} (${deleteTarget?.original_filename ?? ""}) from history? Already-saved student records and predictions remain intact.`}
        confirmLabel={deleting ? "Deleting..." : "Delete"}
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </Card>
  );
}
