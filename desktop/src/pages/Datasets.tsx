import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Database, Download, Plus, Trash2, Upload } from "lucide-react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import Input from "../components/ui/Input";
import Modal from "../components/ui/Modal";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import {
  batchPredictDropout,
  cleanDatasetPreview,
  deleteDataset,
  exportDatasetUrl,
  getDatasetPreview,
  getDatasetProfile,
  getDatasets,
  splitDatasetPreview,
  updateDatasetConfig,
  uploadDataset,
  type DatasetProfileResponse,
  type DatasetRegistryItem,
  type DropoutPredictionResult,
} from "../services/api";

export default function Datasets() {
  const { notify } = useToast();

  const [datasets, setDatasets] = useState<DatasetRegistryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tab, setTab] = useState<"profile" | "preview" | "prep">("profile");

  const [profile, setProfile] = useState<DatasetProfileResponse | null>(null);
  const [preview, setPreview] = useState<{
    columns: string[];
    total_rows: number;
    rows: Array<Record<string, unknown>>;
  } | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // Target & prep controls
  const [targetCol, setTargetCol] = useState("");
  const [dropDuplicates, setDropDuplicates] = useState(true);
  const [dropMissingRows, setDropMissingRows] = useState(false);
  const [cleanResult, setCleanResult] = useState<Awaited<
    ReturnType<typeof cleanDatasetPreview>
  > | null>(null);
  const [testSize, setTestSize] = useState(0.2);
  const [randomState, setRandomState] = useState(42);
  const [stratify, setStratify] = useState(true);
  const [splitResult, setSplitResult] = useState<Awaited<
    ReturnType<typeof splitDatasetPreview>
  > | null>(null);

  // Upload modal
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadName, setUploadName] = useState("");
  const [uploadDesc, setUploadDesc] = useState("");
  const [uploadTarget, setUploadTarget] = useState("");
  const [uploading, setUploading] = useState(false);

  // Delete confirm
  const [deleteTarget, setDeleteTarget] = useState<DatasetRegistryItem | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Batch prediction on compatible datasets
  const [batchResults, setBatchResults] = useState<
    Array<DropoutPredictionResult & { row_index: number }> | null
  >(null);
  const [batchRunning, setBatchRunning] = useState(false);

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getDatasets();
      setDatasets(res.items);
      if (res.items.length > 0 && !selectedId) {
        setSelectedId(res.items[0].id);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load datasets.", "error");
    } finally {
      setLoading(false);
    }
  }, [notify, selectedId]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const loadDetail = useCallback(async (id: number) => {
    setDetailLoading(true);
    setCleanResult(null);
    setSplitResult(null);
    setBatchResults(null);
    try {
      const [prof, prev] = await Promise.all([
        getDatasetProfile(id),
        getDatasetPreview(id, 15, 0),
      ]);
      setProfile(prof);
      setPreview(prev);
      setTargetCol(prof.target_column ?? "");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to inspect dataset.", "error");
    } finally {
      setDetailLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    if (selectedId != null) {
      void loadDetail(selectedId);
    }
  }, [selectedId, loadDetail]);

  const handleUploadSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!uploadFile) {
      notify("Please select a CSV or Excel file.", "warning");
      return;
    }
    setUploading(true);
    try {
      const created = await uploadDataset({
        file: uploadFile,
        name: uploadName.trim() || undefined,
        description: uploadDesc.trim() || undefined,
        target_column: uploadTarget.trim() || undefined,
      });
      notify(`Uploaded dataset '${created.name}'.`, "success");
      setUploadOpen(false);
      setUploadFile(null);
      setUploadName("");
      setUploadDesc("");
      setUploadTarget("");
      await loadList();
      setSelectedId(created.id);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed.", "error");
    } finally {
      setUploading(false);
    }
  };

  const handleSaveTarget = async () => {
    if (!selectedId) return;
    try {
      const updated = await updateDatasetConfig(selectedId, {
        target_column: targetCol || null,
      });
      setProfile(updated);
      notify("Updated dataset target column.", "success");
      await loadList();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update config.", "error");
    }
  };

  const handleRunCleanPreview = async () => {
    if (!selectedId) return;
    const res = await cleanDatasetPreview(selectedId, {
      drop_duplicates: dropDuplicates,
      drop_missing_rows: dropMissingRows,
    });
    setCleanResult(res);
  };

  const handleRunSplitPreview = async () => {
    if (!selectedId) return;
    const res = await splitDatasetPreview(selectedId, {
      test_size: testSize,
      random_state: randomState,
      stratify,
    });
    setSplitResult(res);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDataset(deleteTarget.id);
      notify(`Deleted dataset '${deleteTarget.name}'.`, "success");
      if (selectedId === deleteTarget.id) setSelectedId(null);
      setDeleteTarget(null);
      await loadList();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Delete failed.", "error");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Dataset Management
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Registry of benchmark and uploaded CSV/Excel datasets with schema profiling,
            cleaning previews, and stratified split checks.
          </p>
        </div>

        <Button onClick={() => setUploadOpen(true)}>
          <Plus className="h-4 w-4" />
          Upload Dataset
        </Button>
      </header>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Registry Sidebar List */}
        <Card className="space-y-3">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <Database className="h-4 w-4 text-[var(--primary)]" />
            Dataset Registry ({datasets.length})
          </h2>

          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : (
            <div className="space-y-2">
              {datasets.map((ds) => {
                const active = ds.id === selectedId;
                return (
                  <button
                    key={ds.id}
                    type="button"
                    onClick={() => setSelectedId(ds.id)}
                    className={`w-full rounded-xl border p-3 text-left transition-colors ${
                      active
                        ? "border-[var(--primary)] bg-[var(--primary-soft)]"
                        : "border-[var(--border)] bg-[var(--background)] hover:bg-[var(--surface-elevated)]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-semibold text-[var(--text-primary)]">
                        {ds.name}
                      </p>
                      <Badge
                        label={ds.source === "built-in" ? "Built-in" : "Uploaded"}
                        level={ds.source === "built-in" ? "info" : "neutral"}
                      />
                    </div>
                    <p className="mt-1 text-xs text-[var(--text-muted)]">
                      {ds.row_count.toLocaleString()} rows · {ds.column_count} cols · v
                      {ds.dataset_version}
                    </p>
                    <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
                      Schema: {ds.schema_compatibility}
                    </p>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        {/* Dataset Inspector */}
        <Card className="lg:col-span-2">
          {detailLoading || !profile ? (
            <div className="space-y-3">
              <Skeleton className="h-8 w-64" />
              <Skeleton className="h-48 w-full" />
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border)] pb-4">
                <div>
                  <h2 className="text-lg font-bold text-[var(--text-primary)]">
                    {profile.name}
                  </h2>
                  {profile.description && (
                    <p className="mt-1 text-xs text-[var(--text-secondary)]">
                      {profile.description}
                    </p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-2 text-xs">
                    <Badge
                      label={`Target: ${profile.target_column || "None selected"}`}
                      level="info"
                    />
                    <Badge
                      label={`Schema: ${profile.profile.schema_compatibility}`}
                      level="neutral"
                    />
                    {profile.associated_model && (
                      <Badge label={`Model: ${profile.associated_model}`} level="low" />
                    )}
                  </div>
                </div>

                <div className="flex gap-2">
                  <a
                    href={exportDatasetUrl(profile.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export CSV
                  </a>
                  {profile.source !== "built-in" && (
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() =>
                        setDeleteTarget(
                          datasets.find((d) => d.id === profile.id) ?? null
                        )
                      }
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </Button>
                  )}
                </div>
              </div>

              {/* Summary metrics */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                  <p className="text-xs text-[var(--text-muted)]">Rows</p>
                  <p className="tabular-nums text-lg font-bold">
                    {profile.profile.row_count.toLocaleString()}
                  </p>
                </div>
                <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                  <p className="text-xs text-[var(--text-muted)]">Columns</p>
                  <p className="tabular-nums text-lg font-bold">
                    {profile.profile.column_count}
                  </p>
                </div>
                <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                  <p className="text-xs text-[var(--text-muted)]">Missing Cells</p>
                  <p className="tabular-nums text-lg font-bold">
                    {profile.profile.total_missing_cells}
                  </p>
                </div>
                <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                  <p className="text-xs text-[var(--text-muted)]">Duplicate Rows</p>
                  <p className="tabular-nums text-lg font-bold">
                    {profile.profile.duplicate_rows}
                  </p>
                </div>
              </div>

              {/* Sub-tabs */}
              <div className="flex gap-2 border-b border-[var(--border)] pb-2">
                {(
                  [
                    ["profile", "Column Profile"],
                    ["preview", "Data Preview"],
                    ["prep", "Target, Cleaning & Split"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setTab(key)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                      tab === key
                        ? "bg-[var(--primary)] text-white"
                        : "text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {tab === "profile" && (
                <div className="space-y-4">
                  {profile.target_summary && (
                    <div className="rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 text-xs">
                      <p className="font-semibold text-[var(--text-primary)]">
                        Target Distribution ({profile.target_column})
                      </p>
                      {profile.target_summary.kind === "regression" ? (
                        <p className="mt-1 text-[var(--text-secondary)]">
                          Min: {profile.target_summary.min} · Max: {profile.target_summary.max}{" "}
                          · Mean: {profile.target_summary.mean} · Std:{" "}
                          {profile.target_summary.std}
                        </p>
                      ) : (
                        <div className="mt-2 flex flex-wrap gap-2">
                          {Object.entries(profile.target_summary.class_counts).map(
                            ([k, v]) => (
                              <Badge key={k} label={`${k}: ${v}`} level="neutral" />
                            )
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  <div className="max-h-72 overflow-y-auto rounded-lg border border-[var(--border)]">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                        <tr>
                          <th className="px-3 py-2">Column</th>
                          <th className="px-3 py-2">Type</th>
                          <th className="px-3 py-2">Non-Null</th>
                          <th className="px-3 py-2">Missing</th>
                          <th className="px-3 py-2">Unique</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {profile.profile.columns.map((c) => (
                          <tr key={c.name}>
                            <td className="px-3 py-1.5 font-medium">{c.name}</td>
                            <td className="px-3 py-1.5 text-[var(--text-secondary)]">
                              {c.dtype}
                            </td>
                            <td className="tabular-nums px-3 py-1.5">{c.non_null}</td>
                            <td className="tabular-nums px-3 py-1.5">
                              {c.missing} ({c.missing_pct}%)
                            </td>
                            <td className="tabular-nums px-3 py-1.5">{c.unique}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {tab === "preview" && preview && (
                <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                      <tr>
                        {preview.columns.slice(0, 10).map((col) => (
                          <th key={col} className="whitespace-nowrap px-3 py-2">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {preview.rows.map((r, i) => (
                        <tr key={i}>
                          {preview.columns.slice(0, 10).map((col) => (
                            <td key={col} className="whitespace-nowrap px-3 py-1.5">
                              {r[col] == null ? "—" : String(r[col])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {tab === "prep" && (
                <div className="space-y-5 text-sm">
                  <div className="rounded-lg border border-[var(--border)] p-4">
                    <h3 className="font-semibold">Target Column Configuration</h3>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <div className="w-64">
                        <Select
                          value={targetCol}
                          onChange={(e) => setTargetCol(e.target.value)}
                        >
                          <option value="">No target column</option>
                          {profile.profile.columns.map((c) => (
                            <option key={c.name} value={c.name}>
                              {c.name}
                            </option>
                          ))}
                        </Select>
                      </div>
                      <Button size="sm" onClick={() => void handleSaveTarget()}>
                        Save Target
                      </Button>
                    </div>
                  </div>

                  <div className="rounded-lg border border-[var(--border)] p-4">
                    <h3 className="font-semibold">Dataset Cleaning Preview</h3>
                    <div className="mt-2 flex flex-wrap gap-4 text-xs">
                      <label className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={dropDuplicates}
                          onChange={(e) => setDropDuplicates(e.target.checked)}
                        />
                        Drop duplicate rows
                      </label>
                      <label className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={dropMissingRows}
                          onChange={(e) => setDropMissingRows(e.target.checked)}
                        />
                        Drop rows with missing cells
                      </label>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void handleRunCleanPreview()}
                      >
                        Preview Cleaning
                      </Button>
                    </div>
                    {cleanResult && (
                      <p className="mt-3 text-xs text-[var(--text-secondary)]">
                        Original: {cleanResult.original_rows} rows → Resulting:{" "}
                        {cleanResult.resulting_rows} rows (duplicates removed:{" "}
                        {cleanResult.duplicates_removed}, missing rows removed:{" "}
                        {cleanResult.missing_rows_removed}).
                      </p>
                    )}
                  </div>

                  <div className="rounded-lg border border-[var(--border)] p-4">
                    <h3 className="font-semibold">Train / Test Split Preview</h3>
                    <div className="mt-2 grid gap-3 sm:grid-cols-3">
                      <div>
                        <label className="mb-1 block text-xs text-[var(--text-muted)]">
                          Test size (0.05–0.50)
                        </label>
                        <Input
                          type="number"
                          step="0.05"
                          min={0.05}
                          max={0.5}
                          value={testSize}
                          onChange={(e) => setTestSize(Number(e.target.value))}
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs text-[var(--text-muted)]">
                          Random state
                        </label>
                        <Input
                          type="number"
                          value={randomState}
                          onChange={(e) => setRandomState(Number(e.target.value))}
                        />
                      </div>
                      <div className="flex items-end gap-3">
                        <label className="flex items-center gap-2 text-xs">
                          <input
                            type="checkbox"
                            checked={stratify}
                            onChange={(e) => setStratify(e.target.checked)}
                          />
                          Stratify
                        </label>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => void handleRunSplitPreview()}
                        >
                          Simulate Split
                        </Button>
                      </div>
                    </div>
                    {splitResult && (
                      <div className="mt-3 text-xs text-[var(--text-secondary)]">
                        Train: {splitResult.train_rows} rows · Test:{" "}
                        {splitResult.test_rows} rows · Stratified:{" "}
                        {splitResult.stratified ? "Yes" : "No"}
                      </div>
                    )}
                  </div>

                  {profile.profile.schema_compatibility === "dropout_sem1_compatible" &&
                    preview && (
                      <div className="rounded-lg border border-[var(--border)] p-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <h3 className="font-semibold">
                              Batch Dropout Prediction (Preview Rows)
                            </h3>
                            <p className="text-xs text-[var(--text-muted)]">
                              This dataset matches the 20-feature sem1 schema. Run batch
                              inference on the {preview.rows.length} preview rows without
                              altering stored student history.
                            </p>
                          </div>
                          <Button
                            size="sm"
                            disabled={batchRunning}
                            onClick={async () => {
                              setBatchRunning(true);
                              try {
                                const res = await batchPredictDropout(preview.rows);
                                setBatchResults(res.items);
                                notify(
                                  `Batch prediction finished: ${res.succeeded}/${res.total} succeeded.`,
                                  "success"
                                );
                              } catch (err) {
                                notify(
                                  err instanceof Error
                                    ? err.message
                                    : "Batch prediction failed.",
                                  "error"
                                );
                              } finally {
                                setBatchRunning(false);
                              }
                            }}
                          >
                            {batchRunning ? "Running..." : "Run Batch Prediction"}
                          </Button>
                        </div>

                        {batchResults && (
                          <div className="mt-3 max-h-48 overflow-y-auto rounded-lg border border-[var(--border)]">
                            <table className="w-full text-left text-xs">
                              <thead className="bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                                <tr>
                                  <th className="px-3 py-1.5">Row</th>
                                  <th className="px-3 py-1.5">Status</th>
                                  <th className="px-3 py-1.5">Probability</th>
                                  <th className="px-3 py-1.5">Risk Level</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-[var(--border)]">
                                {batchResults.map((b) => (
                                  <tr key={b.row_index}>
                                    <td className="px-3 py-1">#{b.row_index}</td>
                                    <td className="px-3 py-1">{b.ok ? "OK" : "Refused"}</td>
                                    <td className="tabular-nums px-3 py-1">
                                      {b.dropout_probability != null
                                        ? `${(b.dropout_probability * 100).toFixed(2)}%`
                                        : "—"}
                                    </td>
                                    <td className="px-3 py-1">{b.risk_level ?? b.error}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </div>
                    )}
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* Upload Dataset Modal */}
      <Modal
        open={uploadOpen}
        title="Upload CSV / Excel Dataset"
        onClose={() => setUploadOpen(false)}
      >
        <form onSubmit={(e) => void handleUploadSubmit(e)} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Dataset File (.csv, .xlsx, .xls) *
            </label>
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--background)] p-2 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Dataset Name
            </label>
            <Input
              placeholder="Optional display name"
              value={uploadName}
              onChange={(e) => setUploadName(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Target Column (optional)
            </label>
            <Input
              placeholder="e.g., Target or G3"
              value={uploadTarget}
              onChange={(e) => setUploadTarget(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Description
            </label>
            <Input
              placeholder="Source or cohort notes"
              value={uploadDesc}
              onChange={(e) => setUploadDesc(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="secondary"
              onClick={() => setUploadOpen(false)}
              disabled={uploading}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={uploading}>
              <Upload className="h-4 w-4" />
              {uploading ? "Uploading..." : "Upload & Profile"}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Uploaded Dataset"
        message={
          deleteTarget
            ? `Delete '${deleteTarget.name}' from the dataset registry and local disk?`
            : ""
        }
        confirmLabel="Delete Dataset"
        busy={deleting}
        onConfirm={() => void handleDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
