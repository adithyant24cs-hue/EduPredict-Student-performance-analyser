import { useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, CheckCircle2, Info, RotateCcw, Sparkles } from "lucide-react";
import Badge from "../components/ui/Badge";
import BatchHistoryPanel from "../components/bulk/BatchHistoryPanel";
import BulkUploadWorkflow from "../components/bulk/BulkUploadWorkflow";
import ModuleModeTabs, { type ModuleTab } from "../components/bulk/ModuleModeTabs";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import Input from "../components/ui/Input";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import {
  getDropoutSchema,
  getStudents,
  predictDropout,
  type DropoutPredictionResult,
  type PredictionSchemaResponse,
  type Student,
} from "../services/api";
import type { PageId } from "../types/navigation";

export default function DropoutPrediction({
  initialStudentId,
  onNavigate,
}: {
  initialStudentId?: number | null;
  onNavigate?: (page: PageId, studentId?: number) => void;
}) {
  const { notify } = useToast();

  const [schema, setSchema] = useState<PredictionSchemaResponse | null>(null);
  const [students, setStudents] = useState<Student[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState<string>(
    initialStudentId ? String(initialStudentId) : ""
  );
  const [values, setValues] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<DropoutPredictionResult | null>(null);
  const [sampleLoaded, setSampleLoaded] = useState(false);
  const [activeTab, setActiveTab] = useState<ModuleTab>("individual");
  const [inspectBatchId, setInspectBatchId] = useState<number | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [sch, st] = await Promise.all([
          getDropoutSchema(),
          getStudents({ limit: 200 }),
        ]);
        if (!active) return;
        setSchema(sch);
        setStudents(st.items);
      } catch (err) {
        notify(
          err instanceof Error ? err.message : "Failed to load prediction schema.",
          "error"
        );
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [notify]);

  const formatCodeLabel = (feature: string, code: number): string => {
    const labels = schema?.code_labels?.[feature];
    const lbl = labels?.[String(code)];
    if (schema?.yes_no_features.includes(feature)) {
      return lbl ?? String(code);
    }
    return lbl ? `${code} — ${lbl}` : String(code);
  };

  const handleLoadSmokeSample = () => {
    if (!schema?.smoke_test_sample) return;
    const next: Record<string, string> = {};
    for (const [k, v] of Object.entries(schema.smoke_test_sample)) {
      next[k] = String(v);
    }
    setValues(next);
    setSampleLoaded(true);
    setResult(null);
  };

  const handleClear = () => {
    setValues({});
    setSampleLoaded(false);
    setResult(null);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!schema) return;

    const payload: Record<string, string | number | null> = {};
    for (const feat of schema.required_features) {
      const raw = values[feat];
      payload[feat] = raw !== undefined && raw.trim() !== "" ? Number(raw) : null;
    }

    setSubmitting(true);
    try {
      const res = await predictDropout(
        payload,
        selectedStudentId ? Number(selectedStudentId) : null
      );
      setResult(res);
      if (res.ok) {
        notify(
          res.prediction_record?.saved
            ? "Dropout risk predicted and saved to history."
            : "Dropout risk estimate computed (unsaved).",
          "success"
        );
      } else {
        notify(res.error || "Prediction blocked due to incomplete inputs.", "warning");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Prediction failed.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Dropout Prediction
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            All 20 required enrollment &amp; first-semester features are validated strictly
            against the trained Logistic Regression pipeline ({schema?.model_version}).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <ModuleModeTabs
            activeTab={activeTab}
            onChange={setActiveTab}
            individualLabel="Individual Prediction"
            bulkLabel="Bulk Prediction"
          />
          {activeTab === "individual" && (
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={handleLoadSmokeSample}>
                Load Technical Smoke-Test Row
              </Button>
              <Button variant="ghost" size="sm" onClick={handleClear}>
                <RotateCcw className="h-3.5 w-3.5" />
                Clear Form
              </Button>
            </div>
          )}
        </div>
      </header>

      {activeTab === "bulk" && (
        <BulkUploadWorkflow
          module="dropout_prediction"
          inspectBatchId={inspectBatchId}
          onBatchCompleted={() => setHistoryRefresh((n) => n + 1)}
        />
      )}

      {activeTab === "history" && (
        <BatchHistoryPanel
          module="dropout_prediction"
          refreshTrigger={historyRefresh}
          onInspectBatch={(id) => {
            setInspectBatchId(id);
            setActiveTab("bulk");
          }}
        />
      )}

      {activeTab === "individual" && (
        <>

      {sampleLoaded && (
        <div className="flex items-start gap-2 rounded-xl border border-[var(--warning)]/40 bg-[var(--warning-soft)] px-4 py-3 text-xs text-[var(--text-primary)]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" />
          <span>
            Technical smoke-test sample (UCI row 0) loaded for verification. Clear or replace
            values before assessing a real student.
          </span>
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-3">
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5 xl:col-span-2">
          {/* Student Assignment */}
          <Card>
            <h2 className="mb-2 text-base font-semibold">
              Student Association (Optional)
            </h2>
            <p className="mb-3 text-xs text-[var(--text-muted)]">
              Select a registered student to persist this prediction to SQLite history, or leave
              blank for an unsaved estimate.
            </p>
            <Select
              aria-label="Select registered student"
              value={selectedStudentId}
              onChange={(e) => setSelectedStudentId(e.target.value)}
            >
              <option value="">Unsaved estimate (no student linked)</option>
              {students.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.student_id} — {st.student_name}
                  {st.department ? ` (${st.department})` : ""}
                </option>
              ))}
            </Select>
          </Card>

          {schema?.form_groups.map((group) => (
            <Card key={group.title}>
              <h2 className="mb-4 text-base font-semibold text-[var(--text-primary)]">
                {group.title}
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                {group.fields.map((field) => (
                  <div key={field.name}>
                    <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                      {field.name} *
                    </label>
                    {field.kind === "select" ? (
                      <Select
                        aria-label={field.name}
                        value={values[field.name] ?? ""}
                        onChange={(e) =>
                          setValues((prev) => ({
                            ...prev,
                            [field.name]: e.target.value,
                          }))
                        }
                      >
                        <option value="">Select value...</option>
                        {(field.options ?? []).map((opt) => (
                          <option key={opt} value={String(opt)}>
                            {formatCodeLabel(field.name, opt)}
                          </option>
                        ))}
                      </Select>
                    ) : (
                      <Input
                        type="number"
                        aria-label={field.name}
                        min={field.min}
                        max={field.max}
                        step={field.step ?? (field.is_int ? 1 : 0.1)}
                        placeholder={`Range: ${field.min} to ${field.max}`}
                        value={values[field.name] ?? ""}
                        onChange={(e) =>
                          setValues((prev) => ({
                            ...prev,
                            [field.name]: e.target.value,
                          }))
                        }
                      />
                    )}
                    {field.help && (
                      <p className="mt-1 text-[11px] text-[var(--text-muted)]">
                        {field.help}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          ))}

          <div className="flex justify-end">
            <Button type="submit" disabled={submitting}>
              <AlertTriangle className="h-4 w-4" />
              {submitting ? "Running Model..." : "Predict Dropout Risk"}
            </Button>
          </div>
        </form>

        {/* Prediction Result Column */}
        <div className="space-y-5">
          <Card>
            <h2 className="mb-3 text-base font-semibold">Prediction Result</h2>
            {!result ? (
              <p className="text-sm text-[var(--text-muted)]">
                Complete all 20 required fields and click Predict Dropout Risk to view the
                estimated risk score and drivers.
              </p>
            ) : !result.ok ? (
              <div className="space-y-3">
                <div className="rounded-lg border border-[var(--danger)]/40 bg-[var(--danger-soft)] p-3 text-xs text-[var(--danger)]">
                  <p className="font-semibold">{result.error}</p>
                </div>
                {result.missing_features && result.missing_features.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold text-[var(--text-secondary)]">
                      Missing fields ({result.missing_features.length}):
                    </p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-[var(--text-muted)]">
                      {result.missing_features.map((f) => (
                        <li key={f}>{f}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {result.invalid_features &&
                  Object.keys(result.invalid_features).length > 0 && (
                    <div className="space-y-1 text-xs text-[var(--danger)]">
                      {Object.entries(result.invalid_features).map(([k, msg]) => (
                        <p key={k}>
                          {k}: {msg}
                        </p>
                      ))}
                    </div>
                  )}
              </div>
            ) : (
              <div className="space-y-4">
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-elevated)] p-4 text-center">
                  <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">
                    Estimated Dropout Score
                  </p>
                  <p className="tabular-nums mt-1 text-4xl font-bold text-[var(--text-primary)]">
                    {((result.dropout_probability ?? 0) * 100).toFixed(2)}%
                  </p>
                  <div className="mt-2 flex items-center justify-center gap-2">
                    <Badge
                      label={`${result.risk_level} Risk`}
                      level={
                        result.risk_level === "High"
                          ? "high"
                          : result.risk_level === "Medium"
                          ? "medium"
                          : "low"
                      }
                    />
                    {result.prediction_record?.saved && (
                      <Badge label="Saved to History" level="info" />
                    )}
                  </div>
                  <p className="mt-2 text-xs text-[var(--text-muted)]">
                    Alert threshold:{" "}
                    {((result.alert_threshold ?? 0.4) * 100).toFixed(0)}% · Model:{" "}
                    {result.model_version}
                  </p>
                </div>

                {result.warnings && result.warnings.length > 0 && (
                  <div className="rounded-lg border border-[var(--warning)]/40 bg-[var(--warning-soft)] p-3 text-xs text-[var(--warning)]">
                    {result.warnings.map((w, i) => (
                      <p key={i}>• {w}</p>
                    ))}
                  </div>
                )}

                {result.explanation && result.explanation.length > 0 && (
                  <div className="space-y-1.5 text-xs text-[var(--text-secondary)]">
                    <p className="font-semibold text-[var(--text-primary)]">
                      Explanation
                    </p>
                    {result.explanation.map((line, i) => (
                      <p key={i} className="flex items-start gap-1.5">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--primary)]" />
                        <span>{line}</span>
                      </p>
                    ))}
                  </div>
                )}

                {selectedStudentId && onNavigate && (
                  <Button
                    size="sm"
                    variant="secondary"
                    className="w-full"
                    onClick={() =>
                      onNavigate("ai-insights", Number(selectedStudentId))
                    }
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    View Recommendations &amp; Insights
                  </Button>
                )}

                <p className="text-[11px] leading-relaxed text-[var(--text-muted)]">
                  {result.disclaimer}
                </p>
              </div>
            )}
          </Card>
        </div>
      </div>
        </>
      )}
    </div>
  );
}
