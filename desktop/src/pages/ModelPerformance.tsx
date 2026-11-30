import { useEffect, useState } from "react";
import { Award, Info } from "lucide-react";
import Badge from "../components/ui/Badge";
import Card from "../components/ui/Card";
import ChartCard from "../components/ui/ChartCard";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import StatCard from "../components/ui/StatCard";
import { useToast } from "../context/ToastContext";
import {
  getModelsEvaluation,
  type ModelsEvaluationResponse,
} from "../services/api";

function LineCurveSvg({
  xs,
  ys,
  xLabel,
  yLabel,
  diagonal = false,
  color = "var(--primary)",
}: {
  xs: number[];
  ys: number[];
  xLabel: string;
  yLabel: string;
  diagonal?: boolean;
  color?: string;
}) {
  const w = 320;
  const h = 210;
  const pad = 28;
  const plotW = w - pad * 2;
  const plotH = h - pad * 2;

  const points = xs
    .map((x, i) => {
      const px = pad + x * plotW;
      const py = pad + (1 - (ys[i] ?? 0)) * plotH;
      return `${px.toFixed(1)},${py.toFixed(1)}`;
    })
    .join(" ");

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full max-w-md">
      <rect
        x={pad}
        y={pad}
        width={plotW}
        height={plotH}
        fill="var(--background)"
        stroke="var(--border)"
      />
      {diagonal && (
        <line
          x1={pad}
          y1={pad + plotH}
          x2={pad + plotW}
          y2={pad}
          stroke="var(--text-muted)"
          strokeDasharray="4 4"
          strokeWidth="1"
        />
      )}
      {points && (
        <polyline
          fill="none"
          stroke={color}
          strokeWidth="2.5"
          points={points}
        />
      )}
      <text
        x={w / 2}
        y={h - 6}
        textAnchor="middle"
        fontSize="10"
        fill="var(--text-secondary)"
      >
        {xLabel}
      </text>
      <text
        x={10}
        y={h / 2}
        textAnchor="middle"
        fontSize="10"
        fill="var(--text-secondary)"
        transform={`rotate(-90 10 ${h / 2})`}
      >
        {yLabel}
      </text>
    </svg>
  );
}

export default function ModelPerformance() {
  const { notify } = useToast();
  const [data, setData] = useState<ModelsEvaluationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedThreshold, setSelectedThreshold] = useState("0.4");
  const [activeTab, setActiveTab] = useState<"dropout" | "academic">("dropout");

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await getModelsEvaluation();
        if (active) setData(res);
      } catch (err) {
        notify(
          err instanceof Error ? err.message : "Failed to load model evaluation.",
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

  if (loading || !data) {
    return <Skeleton className="h-72 w-full" />;
  }

  const dm = data.dropout_model;
  const ev = dm.evaluation;
  const activeTh =
    ev.threshold_comparison.find(
      (t) => Math.abs(t.threshold - Number(selectedThreshold)) < 0.01
    ) ?? ev.threshold_comparison[2];
  const cm = activeTh?.confusion_matrix ?? [
    [0, 0],
    [0, 0],
  ];

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Model Performance &amp; Evaluation
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Metrics computed exclusively on stratified held-out test partitions (never training
            data).
          </p>
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("dropout")}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold ${
              activeTab === "dropout"
                ? "bg-[var(--primary)] text-white"
                : "border border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)]"
            }`}
          >
            Dropout Model (UCI 697)
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("academic")}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold ${
              activeTab === "academic"
                ? "bg-[var(--primary)] text-white"
                : "border border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)]"
            }`}
          >
            Academic Performance Models (G3)
          </button>
        </div>
      </header>

      {activeTab === "dropout" ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Primary Model"
              value={dm.model_name}
              description={`${dm.feature_set} (${dm.n_features} features)`}
              icon={<Award className="h-4 w-4" />}
              tone="primary"
            />
            <StatCard
              title="Held-Out ROC-AUC"
              value={ev.roc_auc.toFixed(3)}
              description={`Avg Precision: ${ev.average_precision.toFixed(3)}`}
              tone="success"
            />
            <StatCard
              title={`Recall @ ${(activeTh.threshold * 100).toFixed(0)}%`}
              value={`${(activeTh.recall * 100).toFixed(1)}%`}
              description={`Precision: ${(activeTh.precision * 100).toFixed(1)}% · F1: ${activeTh.f1.toFixed(3)}`}
              tone="warning"
            />
            <StatCard
              title="Test Partition Size"
              value={ev.n_test_verified}
              description={`Dropout share: ${(ev.test_dropout_rate * 100).toFixed(1)}% | Train: ${dm.training.n_train}`}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <ChartCard
              title="ROC Curve (Held-Out Test Set)"
              subtitle={`Area Under Curve (ROC-AUC) = ${ev.roc_auc.toFixed(4)}`}
            >
              <LineCurveSvg
                xs={ev.roc_curve.fpr}
                ys={ev.roc_curve.tpr}
                xLabel="False Positive Rate"
                yLabel="True Positive Rate (Recall)"
                diagonal
                color="var(--primary)"
              />
            </ChartCard>

            <ChartCard
              title="Precision-Recall Curve"
              subtitle={`Average Precision = ${ev.average_precision.toFixed(4)} (imbalanced 32% dropout class)`}
            >
              <LineCurveSvg
                xs={ev.pr_curve.recall}
                ys={ev.pr_curve.precision}
                xLabel="Recall"
                yLabel="Precision"
                color="var(--accent)"
              />
            </ChartCard>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Threshold & Confusion Matrix */}
            <Card>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold">
                    Confusion Matrix &amp; Threshold Analysis
                  </h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Default alert threshold is 0.40 to prioritize recall of at-risk students
                  </p>
                </div>
                <div className="w-36">
                  <Select
                    aria-label="Select decision threshold"
                    value={selectedThreshold}
                    onChange={(e) => setSelectedThreshold(e.target.value)}
                  >
                    {ev.threshold_comparison.map((t) => (
                      <option key={t.threshold} value={String(t.threshold)}>
                        Threshold {t.threshold.toFixed(2)}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div className="mb-4 grid grid-cols-2 gap-3 text-center text-xs">
                <div className="rounded-lg border border-[var(--border)] bg-[var(--success-soft)] p-3">
                  <p className="text-[var(--text-secondary)]">True Negative (Non-Dropout)</p>
                  <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--success)]">
                    {cm[0][0]}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--border)] bg-[var(--warning-soft)] p-3">
                  <p className="text-[var(--text-secondary)]">False Positive (Flagged)</p>
                  <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--warning)]">
                    {cm[0][1]}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--border)] bg-[var(--danger-soft)] p-3">
                  <p className="text-[var(--text-secondary)]">False Negative (Missed)</p>
                  <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--danger)]">
                    {cm[1][0]}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--border)] bg-[var(--primary-soft)] p-3">
                  <p className="text-[var(--text-secondary)]">True Positive (Caught)</p>
                  <p className="tabular-nums mt-1 text-2xl font-bold text-[var(--primary)]">
                    {cm[1][1]}
                  </p>
                </div>
              </div>

              <div className="overflow-x-auto text-xs">
                <table className="w-full text-left">
                  <thead className="border-b border-[var(--border)] text-[var(--text-muted)]">
                    <tr>
                      <th className="py-1.5">Threshold</th>
                      <th className="py-1.5">Accuracy</th>
                      <th className="py-1.5">Precision</th>
                      <th className="py-1.5">Recall</th>
                      <th className="py-1.5">F1</th>
                      <th className="py-1.5">Flagged</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {ev.threshold_comparison.map((t) => (
                      <tr
                        key={t.threshold}
                        className={
                          Math.abs(t.threshold - Number(selectedThreshold)) < 0.01
                            ? "bg-[var(--primary-soft)] font-semibold"
                            : ""
                        }
                      >
                        <td className="tabular-nums py-1.5">{t.threshold.toFixed(2)}</td>
                        <td className="tabular-nums py-1.5">{t.accuracy}</td>
                        <td className="tabular-nums py-1.5">{t.precision}</td>
                        <td className="tabular-nums py-1.5">{t.recall}</td>
                        <td className="tabular-nums py-1.5">{t.f1}</td>
                        <td className="tabular-nums py-1.5">{t.flagged_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            {/* Feature Importance */}
            <Card>
              <h2 className="mb-1 text-base font-semibold">
                Feature Importance (Top 10)
              </h2>
              <p className="mb-4 text-xs text-[var(--text-muted)]">
                Grouped absolute coefficients of the active Logistic Regression pipeline
              </p>
              <div className="space-y-2.5">
                {Object.entries(ev.logistic_regression_top_features).map(
                  ([feat, val]) => {
                    const maxVal = Math.max(
                      ...Object.values(ev.logistic_regression_top_features),
                      1
                    );
                    return (
                      <div key={feat}>
                        <div className="mb-1 flex justify-between text-xs">
                          <span className="truncate font-medium">{feat}</span>
                          <span className="tabular-nums font-semibold">
                            {val.toFixed(3)}
                          </span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-[var(--surface-elevated)]">
                          <div
                            className="h-full rounded-full bg-[var(--primary)]"
                            style={{ width: `${(val / maxVal) * 100}%` }}
                          />
                        </div>
                      </div>
                    );
                  }
                )}
              </div>
            </Card>
          </div>

          {/* 9-Model Benchmark Table */}
          <Card>
            <h2 className="mb-3 text-base font-semibold">
              Multi-Feature-Set Model Comparison (Held-Out Test Set)
            </h2>
            <div className="overflow-x-auto text-xs">
              <table className="w-full text-left">
                <thead className="border-b border-[var(--border)] bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="px-3 py-2">Feature Set</th>
                    <th className="px-3 py-2">Model</th>
                    <th className="px-3 py-2">Accuracy</th>
                    <th className="px-3 py-2">Precision</th>
                    <th className="px-3 py-2">Recall</th>
                    <th className="px-3 py-2">F1</th>
                    <th className="px-3 py-2">ROC-AUC</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {dm.model_comparison.map((row, idx) => {
                    const isActive =
                      row.feature_set === "sem1" &&
                      row.model === "Logistic Regression";
                    return (
                      <tr
                        key={idx}
                        className={isActive ? "bg-[var(--primary-soft)] font-semibold" : ""}
                      >
                        <td className="px-3 py-2">{row.feature_set}</td>
                        <td className="px-3 py-2">
                          {row.model}{" "}
                          {isActive && <Badge label="Selected" level="info" />}
                        </td>
                        <td className="tabular-nums px-3 py-2">{row.accuracy}</td>
                        <td className="tabular-nums px-3 py-2">{row.precision}</td>
                        <td className="tabular-nums px-3 py-2">{row.recall}</td>
                        <td className="tabular-nums px-3 py-2">{row.f1}</td>
                        <td className="tabular-nums px-3 py-2">{row.roc_auc}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      ) : (
        <div className="space-y-6">
          {Object.entries(data.academic_models?.tracks ?? {}).map(([key, track]) => (
            <Card key={key}>
              <h2 className="text-lg font-bold capitalize">
                {key} Track ({track.dataset_file} · {track.total_rows} rows)
              </h2>
              <p className="mb-4 text-xs text-[var(--text-muted)]">
                Train: {track.n_train} · Held-out Test: {track.n_test} · Pass threshold: G3
                &gt;= {track.pass_threshold_g3}
              </p>

              <div className="grid gap-6 lg:grid-cols-2">
                {Object.entries(track.feature_sets).map(([fsName, spec]) => (
                  <div
                    key={fsName}
                    className="rounded-xl border border-[var(--border)] bg-[var(--background)] p-4 text-xs"
                  >
                    <p className="text-sm font-semibold uppercase text-[var(--primary)]">
                      {fsName} ({spec.features.length} features)
                    </p>
                    <p className="mt-1 text-[var(--text-secondary)]">
                      Selected Regressor: <strong>{spec.selected_regressor}</strong> (Test
                      RMSE: {spec.uncertainty_rmse})
                    </p>
                    <p className="text-[var(--text-secondary)]">
                      Selected Classifier: <strong>{spec.selected_classifier}</strong>
                    </p>

                    <table className="mt-3 w-full text-left">
                      <thead className="border-b border-[var(--border)] text-[var(--text-muted)]">
                        <tr>
                          <th className="py-1">Classifier</th>
                          <th className="py-1">CV AUC</th>
                          <th className="py-1">Test AUC</th>
                          <th className="py-1">Recall</th>
                          <th className="py-1">F1</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {spec.classification_comparison.map((c) => (
                          <tr key={c.model}>
                            <td className="py-1">{c.model}</td>
                            <td className="tabular-nums py-1">{c.cv_roc_auc}</td>
                            <td className="tabular-nums py-1">{c.roc_auc}</td>
                            <td className="tabular-nums py-1">{c.recall}</td>
                            <td className="tabular-nums py-1">{c.f1}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      <div className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text-muted)]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--primary)]" />
        <span>
          Scikit-learn {dm.versions?.scikit_learn} · Python {dm.versions?.python}. All
          evaluations reflect held-out test splits; training accuracy is never substituted for
          test accuracy.
        </span>
      </div>
    </div>
  );
}
