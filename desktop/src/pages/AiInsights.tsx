import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, BookOpen, Info, Sparkles } from "lucide-react";
import Badge from "../components/ui/Badge";
import Card from "../components/ui/Card";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import {
  getInsightsOverview,
  getStudentRecommendations,
  getStudents,
  type InsightsOverviewResponse,
  type Student,
  type StudentRecommendationsResponse,
} from "../services/api";

export default function AiInsights({
  initialStudentId,
}: {
  initialStudentId?: number | null;
}) {
  const { notify } = useToast();

  const [overview, setOverview] = useState<InsightsOverviewResponse | null>(null);
  const [students, setStudents] = useState<Student[]>([]);
  const [selectedId, setSelectedId] = useState<string>(
    initialStudentId ? String(initialStudentId) : ""
  );
  const [hours, setHours] = useState(15);
  const [recData, setRecData] = useState<StudentRecommendationsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [ov, st] = await Promise.all([
          getInsightsOverview(),
          getStudents({ limit: 200 }),
        ]);
        if (!active) return;
        setOverview(ov);
        setStudents(st.items);
        if (!selectedId && st.items.length > 0) {
          setSelectedId(String(st.items[0].id));
        }
      } catch (err) {
        notify(err instanceof Error ? err.message : "Failed to load insights.", "error");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [notify, selectedId]);

  const loadStudentRec = useCallback(
    async (id: number, hrs: number) => {
      try {
        const res = await getStudentRecommendations(id, hrs);
        setRecData(res);
      } catch (err) {
        notify(
          err instanceof Error ? err.message : "Failed to load recommendations.",
          "error"
        );
      }
    },
    [notify]
  );

  useEffect(() => {
    if (selectedId) {
      void loadStudentRec(Number(selectedId), hours);
    }
  }, [selectedId, hours, loadStudentRec]);

  if (loading) {
    return <Skeleton className="h-64 w-full" />;
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            AI Insights &amp; Recommendations
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Explainable risk patterns, deterministic intervention recommendations, and
            personalized weekly study plans.
          </p>
        </div>

        <Badge
          label={
            overview?.engine_mode === "llm_assisted"
              ? "LLM Assisted (Configured)"
              : "Transparent Rule-Based Engine"
          }
          level="info"
        />
      </header>

      {overview && (
        <div className="flex items-start gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text-secondary)]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--primary)]" />
          <span>{overview.llm_status_note}</span>
        </div>
      )}

      {/* Institutional Insights */}
      {overview && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
              <AlertTriangle className="h-4 w-4 text-[var(--danger)]" />
              Students Requiring Attention
            </h2>
            {overview.students_requiring_attention.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No High or Medium risk students flagged in latest predictions.
              </p>
            ) : (
              <div className="space-y-2">
                {overview.students_requiring_attention.map((st) => (
                  <div
                    key={st.id}
                    className="flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-semibold">{st.student_name}</p>
                      <p className="text-[var(--text-muted)]">{st.student_code}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="tabular-nums font-bold">
                        {(st.risk_score * 100).toFixed(1)}%
                      </span>
                      <Badge
                        label={st.risk_level}
                        level={st.risk_level === "High" ? "high" : "medium"}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
              <Sparkles className="h-4 w-4 text-[var(--primary)]" />
              Dataset-Level Patterns
            </h2>
            <ul className="space-y-2 text-xs text-[var(--text-secondary)]">
              {overview.institutional_patterns.map((p, i) => (
                <li key={i}>• {p}</li>
              ))}
            </ul>
            {overview.weak_subject_patterns.length > 0 && (
              <div className="mt-4 space-y-1.5 border-t border-[var(--border)] pt-3 text-xs">
                <p className="font-semibold text-[var(--text-primary)]">
                  Subjects Averaging Below 60%
                </p>
                {overview.weak_subject_patterns.map((w) => (
                  <div key={w.subject} className="flex justify-between">
                    <span>{w.subject}</span>
                    <span className="tabular-nums font-semibold text-[var(--warning)]">
                      {w.average_percentage}% ({w.entries})
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <h2 className="mb-3 text-base font-semibold">
              Top Model Risk Indicators
            </h2>
            <div className="space-y-2">
              {overview.top_model_risk_indicators.slice(0, 6).map((ind) => (
                <div key={ind.feature}>
                  <div className="mb-0.5 flex justify-between text-xs">
                    <span className="truncate">{ind.feature}</span>
                    <span className="tabular-nums font-semibold">
                      {(ind.importance * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-[var(--surface-elevated)]">
                    <div
                      className="h-full rounded-full bg-[var(--primary)]"
                      style={{ width: `${Math.min(100, ind.importance * 350)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* Individual Recommendations & Study Plan */}
      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border)] pb-4">
          <div>
            <h2 className="text-lg font-semibold">
              Individual Student Recommendations &amp; Study Plan
            </h2>
            <p className="text-xs text-[var(--text-muted)]">
              Every recommendation states the exact recorded value or model signal that triggered it.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="w-60">
              <Select
                aria-label="Select student for recommendations"
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
              >
                <option value="">Select student...</option>
                {students.map((st) => (
                  <option key={st.id} value={st.id}>
                    {st.student_id} — {st.student_name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-[var(--text-secondary)]">Study hrs/wk:</span>
              <input
                type="range"
                min={4}
                max={40}
                value={hours}
                onChange={(e) => setHours(Number(e.target.value))}
              />
              <span className="tabular-nums font-bold">{hours}h</span>
            </div>
          </div>
        </div>

        {recData ? (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-3 lg:col-span-2">
              <p className="text-xs font-semibold text-[var(--text-secondary)]">
                {recData.recommendations.summary}
              </p>
              {recData.recommendations.items.map((item, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-[var(--border)] bg-[var(--background)] p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--text-primary)]">
                      {item.title}
                    </span>
                    <Badge
                      label={item.priority}
                      level={
                        item.priority === "High"
                          ? "high"
                          : item.priority === "Medium"
                          ? "medium"
                          : "low"
                      }
                    />
                  </div>
                  <p className="mt-1.5 text-sm text-[var(--text-secondary)]">
                    {item.action}
                  </p>
                  <p className="mt-2 text-xs text-[var(--text-muted)]">
                    <strong>Trigger reason:</strong> {item.reason}
                  </p>
                </div>
              ))}
              {recData.recommendations.notes.map((n, i) => (
                <p key={i} className="text-xs text-[var(--text-muted)]">
                  Note: {n}
                </p>
              ))}
            </div>

            <div>
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <BookOpen className="h-4 w-4 text-[var(--accent)]" />
                Weekly Study Allocation ({hours} hrs)
              </h3>
              {recData.weekly_study_plan.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">
                  No subjects currently fall below the weak-subject threshold.
                </p>
              ) : (
                <div className="space-y-2">
                  {recData.weekly_study_plan.map((row) => (
                    <div
                      key={row.Subject}
                      className="flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-2 text-xs"
                    >
                      <div>
                        <p className="font-semibold">{row.Subject}</p>
                        <p className="text-[var(--text-muted)]">
                          Current: {row["Current %"]}%
                        </p>
                      </div>
                      <span className="tabular-nums font-bold text-[var(--primary)]">
                        {row["Suggested hours/week"]} hrs/wk
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : (
          <p className="text-xs text-[var(--text-muted)]">
            Select a student to view personalized recommendations.
          </p>
        )}
      </Card>
    </div>
  );
}
