import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Award,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  History,
  Info,
  Laptop,
  RefreshCw,
  ShieldCheck,
  UserPlus,
  Users,
} from "lucide-react";
import ActivityBarChart from "../components/charts/ActivityBarChart";
import RiskDonutChart from "../components/charts/RiskDonutChart";
import InstallAppModal, { EduPredictAppIcon } from "../components/InstallAppModal";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import ChartCard from "../components/ui/ChartCard";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import StatCard from "../components/ui/StatCard";
import { useToast } from "../context/ToastContext";
import {
  getDashboardSummary,
  getInstallStatus,
  getInstallerDownloadUrl,
  launchInstalledDesktop,
  type DashboardSummary,
  type InstallStatusResponse,
} from "../services/api";
import type { PageId } from "../types/navigation";

function riskBadgeLevel(level: string): "low" | "medium" | "high" | "neutral" {
  if (level === "Low") return "low";
  if (level === "Medium") return "medium";
  if (level === "High") return "high";
  return "neutral";
}

export default function Dashboard({
  onNavigate,
}: {
  onNavigate?: (page: PageId) => void;
}) {
  const { notify } = useToast();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [installStatus, setInstallStatus] = useState<InstallStatusResponse | null>(null);
  const [installModalOpen, setInstallModalOpen] = useState(false);
  const [launchingDesktop, setLaunchingDesktop] = useState(false);
  const [daysFilter, setDaysFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(
    async (isRefresh = false, windowVal = daysFilter) => {
      if (isRefresh) setRefreshing(true);
      else setLoading(true);
      setError(null);

      const days = windowVal === "all" ? null : Number(windowVal);
      try {
        const [data, inst] = await Promise.all([
          getDashboardSummary(days),
          getInstallStatus().catch(() => null),
        ]);
        setSummary(data);
        if (inst) setInstallStatus(inst);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to connect to EduPredict backend."
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [daysFilter]
  );

  const handleLaunchInstalled = async () => {
    setLaunchingDesktop(true);
    try {
      const res = await launchInstalledDesktop();
      notify(res.message, "success");
    } catch (err) {
      notify(
        err instanceof Error ? err.message : "Could not launch installed EduPredict app.",
        "error"
      );
    } finally {
      setLaunchingDesktop(false);
    }
  };

  useEffect(() => {
    void loadDashboard(false, daysFilter);
  }, [daysFilter, loadDashboard]);

  const averageProbability = summary?.average_dropout_probability;
  const assessed = summary?.students_with_predictions ?? 0;
  const awaiting =
    summary?.students_awaiting_prediction ??
    Math.max(0, (summary?.total_students ?? 0) - assessed);
  const model = summary?.model_overview;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">Dashboard</h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Institutional academic overview, dropout risk distribution, and recent activity.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="w-40">
            <Select
              aria-label="Filter prediction activity window"
              value={daysFilter}
              onChange={(e) => setDaysFilter(e.target.value)}
            >
              <option value="all">All time</option>
              <option value="7">Last 7 days</option>
              <option value="30">Last 30 days</option>
              <option value="90">Last 90 days</option>
            </Select>
          </div>

          <Button
            variant="secondary"
            onClick={() => void loadDashboard(true, daysFilter)}
            disabled={loading || refreshing}
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} />
            {refreshing ? "Refreshing..." : "Refresh"}
          </Button>
        </div>
      </header>

      {/* Quick Actions */}
      <div className="flex flex-wrap gap-2.5">
        <Button size="sm" onClick={() => onNavigate?.("students")}>
          <UserPlus className="h-3.5 w-3.5" />
          Register Student
        </Button>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onNavigate?.("pdf-intelligence")}
        >
          <FileText className="h-3.5 w-3.5" />
          Upload PDF Marksheet
        </Button>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onNavigate?.("dropout-prediction")}
        >
          <AlertTriangle className="h-3.5 w-3.5" />
          Predict Dropout Risk
        </Button>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onNavigate?.("prediction-history")}
        >
          <History className="h-3.5 w-3.5" />
          Prediction History
        </Button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[var(--danger)]/40 bg-[var(--danger-soft)] p-4"
        >
          <p className="font-semibold text-[var(--danger)]">
            Dashboard connection failed
          </p>
          <p className="mt-1 text-sm text-[var(--text-primary)]">{error}</p>
          <p className="mt-2 text-xs text-[var(--text-secondary)]">
            Check that the FastAPI server is running at http://127.0.0.1:8000.
          </p>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void loadDashboard(false, daysFilter)}
            className="mt-3"
          >
            Try again
          </Button>
        </div>
      )}

      {loading && !summary ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((idx) => (
              <Card key={idx}>
                <Skeleton className="h-4 w-28" />
                <Skeleton className="mt-4 h-8 w-20" />
                <Skeleton className="mt-3 h-3 w-36" />
              </Card>
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <Skeleton className="h-5 w-48" />
              <Skeleton className="mt-4 h-44 w-full" />
            </Card>
            <Card>
              <Skeleton className="h-5 w-48" />
              <Skeleton className="mt-4 h-44 w-full" />
            </Card>
          </div>
        </div>
      ) : summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Total Students"
              value={summary.total_students}
              description={`${assessed} assessed · ${awaiting} awaiting`}
              icon={<Users className="h-4 w-4" />}
              tone="primary"
            />
            <StatCard
              title="High Risk Students"
              value={summary.high_risk_students}
              description="Counted from latest prediction per student"
              icon={<AlertTriangle className="h-4 w-4" />}
              tone="danger"
            />
            <StatCard
              title="Avg Dropout Probability"
              value={
                averageProbability == null
                  ? "—"
                  : `${(averageProbability * 100).toFixed(2)}%`
              }
              description={
                daysFilter === "all"
                  ? "Across all saved prediction records"
                  : `Across predictions in last ${daysFilter} days`
              }
              icon={<Activity className="h-4 w-4" />}
              tone="warning"
            />
            <StatCard
              title="Saved Predictions"
              value={summary.total_predictions}
              description={
                daysFilter === "all"
                  ? "Historical assessments preserved"
                  : `${summary.all_time_predictions ?? summary.total_predictions} all-time records`
              }
              icon={<ShieldCheck className="h-4 w-4" />}
              tone="success"
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <ChartCard
              title="Student Risk Distribution"
              subtitle="Latest prediction per student (excludes repeat historical runs)"
              action={
                <span className="text-xs font-medium text-[var(--text-secondary)]">
                  {assessed} / {summary.total_students} assessed
                </span>
              }
            >
              <RiskDonutChart
                centerValue={assessed}
                centerLabel="Assessed"
                segments={[
                  {
                    label: "Low Risk (<20%)",
                    value: summary.low_risk_students,
                    color: "var(--success)",
                  },
                  {
                    label: "Medium Risk (20–39%)",
                    value: summary.medium_risk_students,
                    color: "var(--warning)",
                  },
                  {
                    label: "High Risk (>=40%)",
                    value: summary.high_risk_students,
                    color: "var(--danger)",
                  },
                ]}
              />
            </ChartCard>

            <ChartCard
              title="Prediction Activity Over Time"
              subtitle={
                daysFilter === "all"
                  ? "Daily saved predictions across all records"
                  : `Daily saved predictions over the last ${daysFilter} days`
              }
            >
              <ActivityBarChart data={summary.activity_over_time ?? []} />
            </ChartCard>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Recent Predictions */}
            <Card className="lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="font-semibold text-[var(--text-primary)]">
                    Recent Prediction Activity
                  </h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Latest saved dropout risk runs
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => onNavigate?.("prediction-history")}
                >
                  View all <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </div>

              {summary.recent_predictions && summary.recent_predictions.length > 0 ? (
                <div className="divide-y divide-[var(--border)]">
                  {summary.recent_predictions.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium text-[var(--text-primary)]">
                          {item.student_name}{" "}
                          <span className="text-xs text-[var(--text-muted)]">
                            ({item.student_code})
                          </span>
                        </p>
                        <p className="text-xs text-[var(--text-muted)]">
                          {item.model_version} · {item.created_at}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="tabular-nums font-semibold text-[var(--text-primary)]">
                          {(item.risk_score * 100).toFixed(2)}%
                        </span>
                        <Badge
                          label={item.risk_level}
                          level={riskBadgeLevel(item.risk_level)}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="py-6 text-center text-sm text-[var(--text-muted)]">
                  No predictions recorded in this period.
                </p>
              )}
            </Card>

            {/* Model Overview */}
            <Card>
              <div className="mb-4 flex items-start justify-between">
                <div>
                  <h2 className="font-semibold text-[var(--text-primary)]">
                    Active Dropout Model
                  </h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Held-out test validation metrics
                  </p>
                </div>
                <Award className="h-5 w-5 text-[var(--primary)]" />
              </div>

              {model ? (
                <div className="space-y-3 text-sm">
                  <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                    <p className="font-semibold text-[var(--text-primary)]">
                      {model.model_name}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)]">
                      Feature set: {model.feature_set} ({model.n_features} features)
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-lg border border-[var(--border)] p-2.5">
                      <p className="text-xs text-[var(--text-muted)]">ROC-AUC</p>
                      <p className="tabular-nums text-lg font-bold text-[var(--text-primary)]">
                        {model.roc_auc != null ? model.roc_auc.toFixed(3) : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-[var(--border)] p-2.5">
                      <p className="text-xs text-[var(--text-muted)]">
                        Recall @ {(model.alert_threshold * 100).toFixed(0)}%
                      </p>
                      <p className="tabular-nums text-lg font-bold text-[var(--text-primary)]">
                        {model.recall_at_threshold != null
                          ? `${(model.recall_at_threshold * 100).toFixed(1)}%`
                          : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-[var(--border)] p-2.5">
                      <p className="text-xs text-[var(--text-muted)]">
                        Precision @ {(model.alert_threshold * 100).toFixed(0)}%
                      </p>
                      <p className="tabular-nums text-lg font-bold text-[var(--text-primary)]">
                        {model.precision_at_threshold != null
                          ? `${(model.precision_at_threshold * 100).toFixed(1)}%`
                          : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-[var(--border)] p-2.5">
                      <p className="text-xs text-[var(--text-muted)]">Test Split</p>
                      <p className="tabular-nums text-lg font-bold text-[var(--text-primary)]">
                        {model.n_test ?? "—"}
                      </p>
                    </div>
                  </div>

                  <Button
                    variant="secondary"
                    size="sm"
                    className="w-full"
                    onClick={() => onNavigate?.("model-performance")}
                  >
                    Inspect full evaluation <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ) : null}
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Recent Students */}
            <Card>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-semibold text-[var(--text-primary)]">
                  Recent Student Registrations
                </h2>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => onNavigate?.("students")}
                >
                  Manage students <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </div>
              {summary.recent_students && summary.recent_students.length > 0 ? (
                <div className="divide-y divide-[var(--border)]">
                  {summary.recent_students.map((st) => (
                    <div
                      key={st.id}
                      className="flex items-center justify-between py-2.5 text-sm"
                    >
                      <div>
                        <p className="font-medium text-[var(--text-primary)]">
                          {st.student_name}
                        </p>
                        <p className="text-xs text-[var(--text-muted)]">
                          {st.student_id} · {st.department || "No department"}
                          {st.semester ? ` · Sem ${st.semester}` : ""}
                        </p>
                      </div>
                      <span className="text-xs text-[var(--text-muted)]">
                        {st.created_at.slice(0, 10)}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="py-4 text-sm text-[var(--text-muted)]">
                  No students registered yet.
                </p>
              )}
            </Card>

            {/* Department Breakdown */}
            <Card>
              <h2 className="mb-3 font-semibold text-[var(--text-primary)]">
                Students by Department
              </h2>
              {summary.department_breakdown &&
              summary.department_breakdown.length > 0 ? (
                <div className="space-y-3">
                  {summary.department_breakdown.map((dept) => {
                    const pct =
                      summary.total_students > 0
                        ? (dept.count / summary.total_students) * 100
                        : 0;
                    return (
                      <div key={dept.department}>
                        <div className="mb-1 flex justify-between text-xs">
                          <span className="font-medium text-[var(--text-secondary)]">
                            {dept.department}
                          </span>
                          <span className="tabular-nums font-semibold text-[var(--text-primary)]">
                            {dept.count} ({pct.toFixed(0)}%)
                          </span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-[var(--surface-elevated)]">
                          <div
                            className="h-full rounded-full bg-[var(--accent)]"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="py-4 text-sm text-[var(--text-muted)]">
                  No department data available yet.
                </p>
              )}
            </Card>
          </div>
        </>
      ) : null}

      <div className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text-muted)]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--primary)]" />
        <span>
          EduPredict analytics and risk scores are statistical decision-support estimates
          and must not independently determine a student&apos;s academic future.
        </span>
      </div>

      {/* Install EduPredict Section */}
      <Card className="border-[var(--primary)]/30">
        <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-center">
          <div className="flex items-start gap-4">
            <EduPredictAppIcon className="h-14 w-14 shrink-0" />
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-bold text-[var(--text-primary)]">
                  Install EduPredict
                </h2>
                <Badge
                  label={`v${installStatus?.installed_version || installStatus?.version || "1.0.0"}`}
                  level="info"
                />
                <Badge
                  label={installStatus?.platform || "Windows 10 / 11 (64-bit)"}
                  level="neutral"
                />
                {installStatus?.is_installed ? (
                  <Badge label="EduPredict is installed" level="low" />
                ) : installStatus?.installer_available ? (
                  <Badge label="Installer Available" level="info" />
                ) : (
                  <Badge label="Build Installer Required" level="medium" />
                )}
              </div>

              <p className="max-w-2xl text-sm text-[var(--text-secondary)]">
                Experience EduPredict as a dedicated Windows desktop application. Install it
                on your computer for convenient access to student analytics, dropout
                prediction and academic insights.
              </p>

              <p className="text-xs text-[var(--text-muted)]">
                {installStatus?.running_in_desktop
                  ? "Running inside the dedicated Windows desktop application with automatic local backend & persistent SQLite storage."
                  : installStatus?.is_installed
                  ? "EduPredict is already installed on this Windows PC. Launch the desktop app directly or review setup details."
                  : installStatus?.installer_available
                  ? `Verified Windows installer (${installStatus.installer_filename}, ${installStatus.installer_size_mb} MB) ready to download.`
                  : "Windows installer has not been generated yet. Run packaging/build_windows.ps1 to build EduPredict-Setup-1.0.0.exe."}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            {installStatus?.running_in_desktop ? (
              <div className="inline-flex items-center gap-2 rounded-lg border border-[var(--success)]/40 bg-[var(--success-soft)] px-3.5 py-2 text-xs font-semibold text-[var(--success)]">
                <CheckCircle2 className="h-4 w-4" />
                EduPredict is installed (v{installStatus.installed_version || installStatus.version})
              </div>
            ) : installStatus?.is_installed ? (
              <>
                {installStatus.can_launch_installed && (
                  <Button
                    onClick={() => void handleLaunchInstalled()}
                    disabled={launchingDesktop}
                  >
                    <ExternalLink className="h-4 w-4" />
                    {launchingDesktop ? "Opening..." : "Open EduPredict"}
                  </Button>
                )}
                <div className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--success)]/40 bg-[var(--success-soft)] px-3 py-2 text-xs font-semibold text-[var(--success)]">
                  <CheckCircle2 className="h-4 w-4" />
                  Installed (v{installStatus.installed_version || installStatus.version})
                </div>
              </>
            ) : installStatus?.installer_available ? (
              <a
                href={getInstallerDownloadUrl()}
                download={installStatus.installer_filename || "EduPredict-Setup-1.0.0.exe"}
                className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[var(--primary-hover)]"
              >
                <Download className="h-4 w-4" />
                Install EduPredict
              </a>
            ) : (
              <Button onClick={() => setInstallModalOpen(true)}>
                <Laptop className="h-4 w-4" />
                Setup Instructions
              </Button>
            )}

            <Button
              variant="secondary"
              onClick={() => setInstallModalOpen(true)}
            >
              Installation Guide
            </Button>
          </div>
        </div>
      </Card>

      <InstallAppModal
        open={installModalOpen}
        onClose={() => setInstallModalOpen(false)}
        status={installStatus}
        onLaunchDesktop={() => void handleLaunchInstalled()}
        launching={launchingDesktop}
      />
    </div>
  );
}
