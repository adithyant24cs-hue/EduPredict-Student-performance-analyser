import { useEffect, useState, type FormEvent } from "react";
import { GraduationCap, Info, RotateCcw } from "lucide-react";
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
  getAcademicPredictionSchema,
  predictAcademicPerformance,
  type AcademicPredictionResponse,
  type AcademicSchemaResponse,
} from "../services/api";

export default function AcademicPrediction() {
  const { notify } = useToast();

  const [schema, setSchema] = useState<AcademicSchemaResponse | null>(null);
  const [subject, setSubject] = useState<"math" | "portuguese">("math");
  const [featureSet, setFeatureSet] = useState<"early" | "midterm">("early");
  const [values, setValues] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<AcademicPredictionResponse | null>(null);
  const [activeTab, setActiveTab] = useState<ModuleTab>("individual");
  const [inspectBatchId, setInspectBatchId] = useState<number | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await getAcademicPredictionSchema();
        if (active) setSchema(res);
      } catch (err) {
        notify(
          err instanceof Error
            ? err.message
            : "Academic prediction models unavailable.",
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

  const activeSpec = schema?.tracks?.[subject]?.feature_sets?.[featureSet];

  const handleLoadSample = () => {
    if (!activeSpec?.sample_test_row) return;
    const next: Record<string, string> = {};
    for (const [k, v] of Object.entries(activeSpec.sample_test_row)) {
      next[k] = String(v);
    }
    setValues(next);
    setResult(null);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeSpec) return;

    const payload: Record<string, string | number | null> = {};
    for (const col of activeSpec.features) {
      const raw = values[col];
      if (raw === undefined || raw.trim() === "") {
        payload[col] = null;
      } else if (col in activeSpec.allowed_values) {
        payload[col] = raw;
      } else {
        payload[col] = Number(raw);
      }
    }

    setSubmitting(true);
    try {
      const res = await predictAcademicPerformance(subject, featureSet, payload);
      setResult(res);
      if (res.ok) {
        notify("Academic grade forecast generated.", "success");
      } else {
        notify(res.error || "Please complete all required features.", "warning");
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Prediction failed.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <Skeleton className="h-64 w-full" />;
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Academic Performance Prediction
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Separate ML workflow trained on UCI Student Performance (G3 final grade on 0–20
            scale), completely isolated from the dropout pipeline.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <ModuleModeTabs
            activeTab={activeTab}
            onChange={setActiveTab}
            individualLabel="Individual Forecast"
            bulkLabel="Bulk Academic Analysis"
          />
          {activeTab === "individual" && (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={handleLoadSample}>
                Load Held-Out Sample Row
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setValues({});
                  setResult(null);
                }}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Clear
              </Button>
            </div>
          )}
        </div>
      </header>

      {activeTab === "bulk" && (
        <BulkUploadWorkflow
          module="academic_prediction"
          inspectBatchId={inspectBatchId}
          onBatchCompleted={() => setHistoryRefresh((n) => n + 1)}
        />
      )}

      {activeTab === "history" && (
        <BatchHistoryPanel
          module="academic_prediction"
          refreshTrigger={historyRefresh}
          onInspectBatch={(id) => {
            setInspectBatchId(id);
            setActiveTab("bulk");
          }}
        />
      )}

      {activeTab === "individual" && (
        <>

      {schema?.leakage_note && (
        <div className="flex items-start gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text-secondary)]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--primary)]" />
          <span>{schema.leakage_note}</span>
        </div>
      )}

      {/* Track & Feature Mode Selection */}
      <Card>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Subject Dataset Track
            </label>
            <Select
              value={subject}
              onChange={(e) => {
                setSubject(e.target.value as "math" | "portuguese");
                setResult(null);
              }}
            >
              <option value="math">Mathematics (student-math, 395 rows)</option>
              <option value="portuguese">Portuguese (student-por, 649 rows)</option>
            </Select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Feature Window
            </label>
            <Select
              value={featureSet}
              onChange={(e) => {
                setFeatureSet(e.target.value as "early" | "midterm");
                setResult(null);
              }}
            >
              <option value="early">
                Early Warning (30 demographic/study features — excludes G1/G2)
              </option>
              <option value="midterm">
                Mid-Term Forecast (32 features — includes G1 &amp; G2)
              </option>
            </Select>
          </div>
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-3">
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4 xl:col-span-2">
          <Card>
            <h2 className="mb-4 text-base font-semibold">
              Input Features ({activeSpec?.features.length ?? 0} required)
            </h2>
            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
              {activeSpec?.features.map((col) => {
                const options = activeSpec.allowed_values[col];
                const range = activeSpec.numeric_ranges[col];
                const help = schema?.feature_descriptions?.[col];
                return (
                  <div key={col} title={help}>
                    <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                      {col} *
                    </label>
                    {options ? (
                      <Select
                        aria-label={col}
                        value={values[col] ?? ""}
                        onChange={(e) =>
                          setValues((p) => ({ ...p, [col]: e.target.value }))
                        }
                      >
                        <option value="">Select...</option>
                        {options.map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </Select>
                    ) : (
                      <Input
                        type="number"
                        aria-label={col}
                        min={range?.[0]}
                        max={range?.[1]}
                        placeholder={range ? `${range[0]}–${range[1]}` : ""}
                        value={values[col] ?? ""}
                        onChange={(e) =>
                          setValues((p) => ({ ...p, [col]: e.target.value }))
                        }
                      />
                    )}
                  </div>
                );
              })}
            </div>

            <div className="mt-5 flex justify-end">
              <Button type="submit" disabled={submitting}>
                <GraduationCap className="h-4 w-4" />
                {submitting ? "Forecasting..." : "Predict Final Grade (G3)"}
              </Button>
            </div>
          </Card>
        </form>

        <div className="space-y-5">
          <Card>
            <h2 className="mb-3 text-base font-semibold">Academic Forecast</h2>
            {!result ? (
              <p className="text-sm text-[var(--text-muted)]">
                Submit all required features to forecast final grade (G3 on 0–20 scale),
                uncertainty interval, and pass/at-risk classification.
              </p>
            ) : !result.ok ? (
              <div className="rounded-lg border border-[var(--danger)]/40 bg-[var(--danger-soft)] p-3 text-xs text-[var(--danger)]">
                {result.error}
              </div>
            ) : (
              <div className="space-y-4">
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-elevated)] p-4 text-center">
                  <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">
                    Predicted Final Grade (G3)
                  </p>
                  <p className="tabular-nums mt-1 text-4xl font-bold text-[var(--text-primary)]">
                    {result.predicted_g3?.toFixed(2)}{" "}
                    <span className="text-base font-normal text-[var(--text-muted)]">
                      / 20
                    </span>
                  </p>
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    Test RMSE range: {result.confidence_interval?.[0]} –{" "}
                    {result.confidence_interval?.[1]} (±{result.uncertainty_rmse})
                  </p>
                  <div className="mt-2 flex justify-center gap-2">
                    <Badge
                      label={result.performance_category ?? ""}
                      level={
                        (result.predicted_g3 ?? 0) >= 14
                          ? "low"
                          : (result.predicted_g3 ?? 0) >= 10
                          ? "medium"
                          : "high"
                      }
                    />
                    <Badge
                      label={`${result.status} (${(
                        (result.at_risk_probability ?? 0) * 100
                      ).toFixed(1)}% at-risk)`}
                      level={result.status === "At Risk" ? "high" : "low"}
                    />
                  </div>
                </div>

                {result.recommendations && (
                  <div className="space-y-1.5 text-xs text-[var(--text-secondary)]">
                    <p className="font-semibold text-[var(--text-primary)]">
                      Academic Suggestions
                    </p>
                    {result.recommendations.map((rec, i) => (
                      <p key={i}>• {rec}</p>
                    ))}
                  </div>
                )}

                <p className="text-[11px] text-[var(--text-muted)]">
                  Regressor: {result.regressor_model} · Classifier: {result.classifier_model}
                </p>
                <p className="text-[11px] text-[var(--text-muted)]">
                  {result.disclaimer}
                </p>
              </div>
            )}
          </Card>

          {activeSpec && (
            <Card>
              <h3 className="mb-2 text-sm font-semibold">
                Held-Out Test Model Comparison ({subject}, {featureSet})
              </h3>
              <div className="overflow-x-auto text-xs">
                <table className="w-full text-left">
                  <thead className="border-b border-[var(--border)] text-[var(--text-muted)]">
                    <tr>
                      <th className="py-1.5">Regressor</th>
                      <th className="py-1.5">Test RMSE</th>
                      <th className="py-1.5">R²</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {activeSpec.regression_comparison.map((row) => (
                      <tr key={row.model}>
                        <td className="py-1.5 font-medium">{row.model}</td>
                        <td className="tabular-nums py-1.5">{row.test_rmse}</td>
                        <td className="tabular-nums py-1.5">{row.test_r2}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      </div>
        </>
      )}
    </div>
  );
}
