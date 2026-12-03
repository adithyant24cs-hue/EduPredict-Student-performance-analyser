import { useCallback, useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText, RefreshCw } from "lucide-react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import Select from "../components/ui/Select";
import { useToast } from "../context/ToastContext";
import {
  getDashboardSummary,
  getReportsHistory,
  getStudentReportUrl,
  getStudents,
  getSystemReportUrl,
  type DashboardSummary,
  type ReportHistoryItem,
  type Student,
} from "../services/api";

export default function Reports() {
  const { notify } = useToast();

  const [students, setStudents] = useState<Student[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [history, setHistory] = useState<ReportHistoryItem[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [stRes, repRes, sumRes] = await Promise.all([
        getStudents({ limit: 200 }),
        getReportsHistory(),
        getDashboardSummary(),
      ]);
      setStudents(stRes.items);
      if (!selectedStudentId && stRes.items.length > 0) {
        setSelectedStudentId(String(stRes.items[0].id));
      }
      setHistory(repRes.items);
      setSummary(sumRes);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load reports.", "error");
    }
  }, [notify, selectedStudentId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const systemReports: Array<{
    key: "institutional" | "dropout" | "model" | "dataset";
    title: string;
    description: string;
  }> = [
    {
      key: "institutional",
      title: "Institutional Summary Report",
      description:
        "Cohort roster, latest student risk distribution, coverage counts, and methodology notes.",
    },
    {
      key: "dropout",
      title: "Dropout Risk Assessment Report",
      description:
        "Complete list of saved dropout probability assessments ordered by risk level.",
    },
    {
      key: "model",
      title: "Model Performance Evaluation Report",
      description:
        "Held-out test comparison across Logistic Regression, Random Forest, and Gradient Boosting.",
    },
    {
      key: "dataset",
      title: "Dataset Registry & Analysis Report",
      description:
        "Summary of benchmark and uploaded datasets, schema tags, row/column counts, and targets.",
    },
  ];

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Reports &amp; Exports
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Generate branded PDF and CSV reports with methodology notes, model versions, and
            clear decision-support disclaimers.
          </p>
        </div>

        <Button variant="secondary" size="sm" onClick={() => void loadData()}>
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh History
        </Button>
      </header>

      {/* Live Institutional Summary Preview */}
      {summary && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Card>
            <p className="text-[11px] text-[var(--text-muted)]">Registered Students</p>
            <p className="tabular-nums mt-1 text-xl font-bold">{summary.total_students}</p>
          </Card>
          <Card>
            <p className="text-[11px] text-[var(--text-muted)]">Dropout Assessed</p>
            <p className="tabular-nums mt-1 text-xl font-bold">
              {summary.students_with_predictions}
            </p>
          </Card>
          <Card>
            <p className="text-[11px] text-[var(--text-muted)]">High Risk (&gt;=40%)</p>
            <p className="tabular-nums mt-1 text-xl font-bold text-[var(--danger)]">
              {summary.high_risk_students}
            </p>
          </Card>
          <Card>
            <p className="text-[11px] text-[var(--text-muted)]">Medium Risk (20–39%)</p>
            <p className="tabular-nums mt-1 text-xl font-bold text-[var(--warning)]">
              {summary.medium_risk_students}
            </p>
          </Card>
          <Card>
            <p className="text-[11px] text-[var(--text-muted)]">Low Risk (&lt;20%)</p>
            <p className="tabular-nums mt-1 text-xl font-bold text-[var(--success)]">
              {summary.low_risk_students}
            </p>
          </Card>
        </div>
      )}

      {/* Individual Student Report */}
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-lg flex-1">
            <h2 className="flex items-center gap-2 text-base font-semibold">
              <FileText className="h-4 w-4 text-[var(--primary)]" />
              Individual Student Comprehensive Report (PDF)
            </h2>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Includes student profile, subject-wise marks table, charts, latest dropout
              estimate, rule-based recommendations, and weekly study plan.
            </p>
            <div className="mt-3">
              <Select
                aria-label="Select student for PDF report"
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
          </div>

          {selectedStudentId ? (
            <a
              href={getStudentReportUrl(Number(selectedStudentId))}
              onClick={() => window.setTimeout(() => void loadData(), 1000)}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
            >
              <Download className="h-4 w-4" />
              Download Student PDF
            </a>
          ) : (
            <Button disabled>Download Student PDF</Button>
          )}
        </div>
      </Card>

      {/* System Reports Grid */}
      <div className="grid gap-4 md:grid-cols-2">
        {systemReports.map((rep) => (
          <Card key={rep.key} className="flex flex-col justify-between gap-4">
            <div>
              <h3 className="flex items-center gap-2 text-base font-semibold">
                <FileSpreadsheet className="h-4 w-4 text-[var(--accent)]" />
                {rep.title}
              </h3>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                {rep.description}
              </p>
            </div>
            <div className="flex gap-2.5">
              <a
                href={getSystemReportUrl(rep.key, "pdf")}
                onClick={() => window.setTimeout(() => void loadData(), 1000)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)]"
              >
                <Download className="h-3.5 w-3.5" />
                Export PDF
              </a>
              <a
                href={getSystemReportUrl(rep.key, "csv")}
                onClick={() => window.setTimeout(() => void loadData(), 1000)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)]"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </a>
            </div>
          </Card>
        ))}
      </div>

      {/* Report Audit Log */}
      <Card>
        <h2 className="mb-3 text-base font-semibold">Generated Report Log</h2>
        {history.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">
            No reports generated in this workspace yet.
          </p>
        ) : (
          <div className="divide-y divide-[var(--border)] text-xs">
            {history.map((h) => (
              <div key={h.id} className="flex items-center justify-between py-2">
                <div>
                  <p className="font-medium text-[var(--text-primary)]">{h.title}</p>
                  <p className="text-[var(--text-muted)]">{h.created_at}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge label={h.report_type} level="neutral" />
                  <Badge label={h.format.toUpperCase()} level="info" />
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
