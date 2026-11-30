import { useCallback, useEffect, useState, type FormEvent } from "react";
import { BarChart3, Plus, Trash2, TrendingDown, TrendingUp } from "lucide-react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import ChartCard from "../components/ui/ChartCard";
import EmptyState from "../components/ui/EmptyState";
import Input from "../components/ui/Input";
import Modal from "../components/ui/Modal";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import StatCard from "../components/ui/StatCard";
import { useToast } from "../context/ToastContext";
import {
  createAcademicRecord,
  deleteAcademicRecord,
  getStudentPerformance,
  getStudents,
  type Student,
  type StudentPerformanceResponse,
} from "../services/api";

const BAND_COLORS: Record<string, string> = {
  Fail: "var(--danger)",
  Weak: "var(--warning)",
  Average: "var(--primary)",
  Good: "var(--success)",
};

export default function StudentAnalytics({
  initialStudentId,
}: {
  initialStudentId?: number | null;
}) {
  const { notify } = useToast();

  const [students, setStudents] = useState<Student[]>([]);
  const [selectedId, setSelectedId] = useState<string>(
    initialStudentId ? String(initialStudentId) : ""
  );
  const [data, setData] = useState<StudentPerformanceResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState({
    semester: "1",
    subject: "",
    marks: "",
    max_marks: "100",
    attendance: "",
  });
  const [saving, setSaving] = useState(false);

  const loadStudents = useCallback(async () => {
    try {
      const res = await getStudents({ limit: 200 });
      setStudents(res.items);
      if (!selectedId && res.items.length > 0) {
        setSelectedId(String(res.items[0].id));
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load students.", "error");
    }
  }, [notify, selectedId]);

  const loadPerformance = useCallback(async (id: number) => {
    setLoading(true);
    try {
      const res = await getStudentPerformance(id);
      setData(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load analytics.", "error");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    void loadStudents();
  }, [loadStudents]);

  useEffect(() => {
    if (selectedId) {
      void loadPerformance(Number(selectedId));
    } else {
      setLoading(false);
    }
  }, [selectedId, loadPerformance]);

  const handleAddRecord = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    const marks = Number(form.marks);
    const maxMarks = Number(form.max_marks);
    if (!form.subject.trim() || Number.isNaN(marks) || Number.isNaN(maxMarks) || maxMarks <= 0) {
      notify("Provide valid subject name, marks, and positive max marks.", "warning");
      return;
    }
    if (marks > maxMarks || marks < 0) {
      notify("Marks must be between 0 and max marks.", "warning");
      return;
    }

    setSaving(true);
    try {
      await createAcademicRecord(Number(selectedId), {
        semester: Number(form.semester),
        subject: form.subject.trim(),
        marks,
        max_marks: maxMarks,
        attendance: form.attendance.trim() ? Number(form.attendance) : null,
      });
      notify("Academic record saved.", "success");
      setAddOpen(false);
      setForm({ semester: "1", subject: "", marks: "", max_marks: "100", attendance: "" });
      await loadPerformance(Number(selectedId));
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save record.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteRecord = async (recId: number) => {
    try {
      await deleteAcademicRecord(recId);
      notify("Record deleted.", "success");
      if (selectedId) await loadPerformance(Number(selectedId));
    } catch (err) {
      notify(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Student Analytics
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Subject marks, semester progression, attendance checks, risk trajectory, and cohort
            benchmarking from stored SQLite records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="w-64">
            <Select
              aria-label="Select student for analytics"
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
          <Button disabled={!selectedId} onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Marks Record
          </Button>
        </div>
      </header>

      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : !selectedId ? (
        <EmptyState
          icon={<BarChart3 className="h-5 w-5" />}
          title="No student selected"
          description="Register a student first or select one from the dropdown above."
        />
      ) : data && !data.ok ? (
        <EmptyState
          icon={<BarChart3 className="h-5 w-5" />}
          title={`No academic records for ${data.student?.student_name ?? "this student"}`}
          description="Add subject marks manually or import a PDF marksheet via PDF Intelligence."
          action={
            <Button onClick={() => setAddOpen(true)}>
              <Plus className="h-4 w-4" />
              Add First Academic Record
            </Button>
          }
        />
      ) : data && data.ok ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Overall Average"
              value={`${data.average_percentage?.toFixed(1)}%`}
              description={`Across ${data.num_subjects} subject record(s)`}
              tone={(data.average_percentage ?? 0) >= 60 ? "success" : "warning"}
            />
            <StatCard
              title="Strongest Subject"
              value={`${data.strongest_subject?.percentage.toFixed(1)}%`}
              description={data.strongest_subject?.subject}
              tone="primary"
            />
            <StatCard
              title="Weakest Subject"
              value={`${data.weakest_subject?.percentage.toFixed(1)}%`}
              description={data.weakest_subject?.subject}
              tone={(data.weakest_subject?.percentage ?? 100) < 40 ? "danger" : "warning"}
            />
            <StatCard
              title="Attendance"
              value={data.attendance ? `${data.attendance.value}%` : "Not recorded"}
              description={
                data.attendance
                  ? `Required: ${data.attendance.required}% (${
                      data.attendance.below_required ? "Below" : "Meets"
                    })`
                  : "No attendance stored in records"
              }
              tone={data.attendance?.below_required ? "danger" : "default"}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Subject-wise Performance Bars */}
            <ChartCard
              title="Subject-Wise Performance"
              subtitle={`Pass threshold: ${data.pass_percentage}% · Weak below: ${data.weak_threshold}%`}
            >
              <div className="space-y-3">
                {(data.subject_details ?? []).map((sub, i) => (
                  <div key={`${sub.Subject}-${i}`}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-medium text-[var(--text-primary)]">
                        {sub.Subject}{" "}
                        {sub.Semester != null && (
                          <span className="text-[var(--text-muted)]">
                            (Sem {sub.Semester})
                          </span>
                        )}
                      </span>
                      <span className="tabular-nums font-semibold">
                        {sub["Marks Obtained"]}/{sub["Max Marks"]} ({sub.Percentage}%) ·{" "}
                        {sub["Performance Band"]}
                      </span>
                    </div>
                    <div className="h-2.5 overflow-hidden rounded-full bg-[var(--surface-elevated)]">
                      <div
                        className="h-full rounded-full transition-all"
                        style={{
                          width: `${Math.min(100, Math.max(0, sub.Percentage))}%`,
                          backgroundColor:
                            BAND_COLORS[sub["Performance Band"]] ?? "var(--primary)",
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </ChartCard>

            {/* Semester Trend & Cohort Comparison */}
            <div className="space-y-6">
              <ChartCard
                title="Semester-Wise Trend"
                subtitle={
                  data.trend_change != null
                    ? `Trend: ${data.trend} (${data.trend_change > 0 ? "+" : ""}${data.trend_change} pts)`
                    : `Status: ${data.trend}`
                }
                action={
                  data.trend === "improving" ? (
                    <TrendingUp className="h-4 w-4 text-[var(--success)]" />
                  ) : data.trend === "declining" ? (
                    <TrendingDown className="h-4 w-4 text-[var(--danger)]" />
                  ) : null
                }
              >
                {data.semester_summary && data.semester_summary.length > 0 ? (
                  <div className="space-y-2.5">
                    {data.semester_summary.map((s) => (
                      <div
                        key={String(s.Semester)}
                        className="flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                      >
                        <span className="font-semibold">Semester {s.Semester}</span>
                        <span className="text-[var(--text-secondary)]">
                          {s.Subjects} subject(s) · {s.Failed} failed
                        </span>
                        <span className="tabular-nums font-bold text-[var(--primary)]">
                          {s.Average_Percentage}%
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[var(--text-muted)]">
                    No semester labels found.
                  </p>
                )}
              </ChartCard>

              <Card>
                <h2 className="mb-2 text-base font-semibold">Cohort Comparison</h2>
                {data.cohort_comparison && (
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                      <p className="text-[var(--text-muted)]">
                        Cohort Avg ({data.cohort_comparison.scope}, n=
                        {data.cohort_comparison.cohort_students})
                      </p>
                      <p className="tabular-nums mt-1 text-lg font-bold">
                        {data.cohort_comparison.cohort_average_percentage != null
                          ? `${data.cohort_comparison.cohort_average_percentage}%`
                          : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg bg-[var(--surface-elevated)] p-3">
                      <p className="text-[var(--text-muted)]">Student vs Cohort</p>
                      <p className="tabular-nums mt-1 text-lg font-bold">
                        {data.cohort_comparison.cohort_average_percentage != null &&
                        data.average_percentage != null
                          ? `${
                              data.average_percentage -
                                data.cohort_comparison.cohort_average_percentage >=
                              0
                                ? "+"
                                : ""
                            }${(
                              data.average_percentage -
                              data.cohort_comparison.cohort_average_percentage
                            ).toFixed(1)}%`
                          : "—"}
                      </p>
                    </div>
                  </div>
                )}
              </Card>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Insights */}
            <Card>
              <h2 className="mb-3 text-base font-semibold">Analytical Findings</h2>
              <ul className="space-y-1.5 text-sm text-[var(--text-secondary)]">
                {(data.insights ?? []).map((line, idx) => (
                  <li key={idx}>• {line}</li>
                ))}
              </ul>
            </Card>

            {/* Risk Score History */}
            <Card>
              <h2 className="mb-3 text-base font-semibold">Dropout Risk History</h2>
              {data.risk_history && data.risk_history.length > 0 ? (
                <div className="space-y-2">
                  {data.risk_history.map((p) => (
                    <div
                      key={p.id}
                      className="flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                    >
                      <span className="text-[var(--text-muted)]">{p.created_at}</span>
                      <div className="flex items-center gap-2">
                        <span className="tabular-nums font-bold">
                          {(p.risk_score * 100).toFixed(2)}%
                        </span>
                        <Badge
                          label={p.risk_level}
                          level={
                            p.risk_level === "High"
                              ? "high"
                              : p.risk_level === "Medium"
                              ? "medium"
                              : "low"
                          }
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[var(--text-muted)]">
                  No dropout predictions recorded for this student yet.
                </p>
              )}
            </Card>
          </div>

          {/* Raw Records Table */}
          <Card>
            <h2 className="mb-3 text-base font-semibold">
              Stored Academic Records ({data.raw_records?.length ?? 0})
            </h2>
            <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="px-3 py-2">Sem</th>
                    <th className="px-3 py-2">Subject</th>
                    <th className="px-3 py-2">Marks</th>
                    <th className="px-3 py-2">Attendance</th>
                    <th className="px-3 py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {(data.raw_records ?? []).map((rec) => (
                    <tr key={rec.id}>
                      <td className="px-3 py-2">{rec.semester}</td>
                      <td className="px-3 py-2 font-medium">{rec.subject}</td>
                      <td className="tabular-nums px-3 py-2">
                        {rec.marks} / {rec.max_marks ?? "?"}
                      </td>
                      <td className="tabular-nums px-3 py-2">
                        {rec.attendance != null ? `${rec.attendance}%` : "—"}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => void handleDeleteRecord(rec.id)}
                          aria-label={`Delete ${rec.subject}`}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      ) : null}

      <Modal
        open={addOpen}
        title="Add Academic Record"
        onClose={() => setAddOpen(false)}
      >
        <form onSubmit={(e) => void handleAddRecord(e)} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Semester *</label>
              <Input
                type="number"
                min={1}
                max={12}
                required
                value={form.semester}
                onChange={(e) => setForm((p) => ({ ...p, semester: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Subject *</label>
              <Input
                required
                placeholder="e.g., Operating Systems"
                value={form.subject}
                onChange={(e) => setForm((p) => ({ ...p, subject: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Marks Obtained *</label>
              <Input
                type="number"
                step="any"
                min={0}
                required
                value={form.marks}
                onChange={(e) => setForm((p) => ({ ...p, marks: e.target.value }))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Max Marks *</label>
              <Input
                type="number"
                step="any"
                min={1}
                required
                value={form.max_marks}
                onChange={(e) => setForm((p) => ({ ...p, max_marks: e.target.value }))}
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">
              Attendance % (optional)
            </label>
            <Input
              type="number"
              step="any"
              min={0}
              max={100}
              placeholder="Leave blank if unknown"
              value={form.attendance}
              onChange={(e) => setForm((p) => ({ ...p, attendance: e.target.value }))}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : "Save Record"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
