
import { useCallback, useEffect, useState } from "react";
import StatCard from "../components/ui/StatCard";
import {
  getDashboardSummary,
  type DashboardSummary,
} from "../services/api";

export default function Dashboard() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }

    setError(null);

    try {
      const data = await getDashboardSummary();
      setSummary(data);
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
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const averageProbability =
    summary?.average_dropout_probability;

  const riskTotal = summary?.students_with_predictions ?? 0;

  const riskPercentage = (count: number) =>
    riskTotal > 0 ? (count / riskTotal) * 100 : 0;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Your academic intelligence overview.
          </p>
        </div>

        <button
          onClick={() => void loadDashboard(true)}
          disabled={loading || refreshing}
          className="rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {refreshing ? "Refreshing..." : "Refresh data"}
        </button>
      </header>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-500/30 bg-red-500/10 p-4"
        >
          <p className="font-semibold text-red-400">
            Dashboard connection failed
          </p>
          <p className="mt-1 text-sm text-slate-300">
            {error}
          </p>
          <p className="mt-2 text-xs text-slate-400">
            Check that the FastAPI server is running at
            http://127.0.0.1:8000.
          </p>
          <button
            onClick={() => void loadDashboard()}
            className="mt-3 text-sm font-semibold text-red-300 hover:text-white"
          >
            Try again
          </button>
        </div>
      )}

      {loading && !summary ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-8 text-center">
          <p className="text-slate-300">
            Loading your dashboard...
          </p>
        </div>
      ) : summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Total Students"
              value={summary.total_students}
              description="Registered student records"
            />

            <StatCard
              title="High Risk Students"
              value={summary.high_risk_students}
              description="Based on latest predictions"
            />

            <StatCard
              title="Average Dropout Probability"
            value={
              averageProbability == null
                 ? "—"
                 : `${(averageProbability * 100).toFixed(2)}%`
            }
              description="Across all saved predictions"
            />

            <StatCard
              title="Total Predictions"
              value={summary.total_predictions}
              description="Saved prediction records"
            />
          </div>

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-white">
                  Student Risk Distribution
                </h2>
                <p className="mt-1 text-sm text-slate-400">
                  Latest prediction for each student
                </p>
              </div>

              <span className="text-sm text-slate-400">
                {riskTotal} students assessed
              </span>
            </div>

            <div className="mt-6 space-y-5">
              {[
                {
                  label: "Low Risk",
                  count: summary.low_risk_students,
                  color: "bg-emerald-500",
                },
                {
                  label: "Medium Risk",
                  count: summary.medium_risk_students,
                  color: "bg-amber-500",
                },
                {
                  label: "High Risk",
                  count: summary.high_risk_students,
                  color: "bg-red-500",
                },
              ].map((item) => (
                <div key={item.label}>
                  <div className="mb-2 flex justify-between text-sm">
                    <span className="text-slate-300">
                      {item.label}
                    </span>
                    <span className="font-semibold text-white">
                      {item.count} ({riskPercentage(item.count).toFixed(1)}%)
                    </span>
                  </div>

                  <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${item.color}`}
                      style={{
                        width: `${riskPercentage(item.count)}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="font-semibold text-white">
              Student Coverage
            </h2>

            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <p className="text-sm text-slate-400">
                  Students with predictions
                </p>
                <p className="mt-1 text-2xl font-bold text-white">
                  {summary.students_with_predictions}
                </p>
              </div>

              <div>
                <p className="text-sm text-slate-400">
                  Students awaiting prediction
                </p>
                <p className="mt-1 text-2xl font-bold text-white">
                  {Math.max(
                    0,
                    summary.total_students -
                      summary.students_with_predictions
                  )}
                </p>
              </div>
            </div>
          </section>
        </>
      ) : (
        !error && (
          <p className="text-sm text-slate-400">
            No dashboard data available.
          </p>
        )
      )}

      <p className="text-xs text-slate-500">
        EduPredict analytics are statistical estimates and should
        support, not replace, academic counselling.
      </p>
    </div>
  );
}
