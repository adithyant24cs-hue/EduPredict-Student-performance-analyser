import { useCallback, useEffect, useState } from "react";
import { Download, Eye, History, Search } from "lucide-react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import DataTable, { type Column } from "../components/ui/DataTable";
import EmptyState from "../components/ui/EmptyState";
import Input from "../components/ui/Input";
import Modal from "../components/ui/Modal";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import {
  getPredictionHistory,
  getPredictionHistoryExportUrl,
  type PredictionHistoryItem,
} from "../services/api";

const PAGE_SIZE = 12;

function riskBadge(level: string): "low" | "medium" | "high" | "neutral" {
  if (level === "Low") return "low";
  if (level === "Medium") return "medium";
  if (level === "High") return "high";
  return "neutral";
}

export default function PredictionHistory() {
  const { notify } = useToast();
  const [items, setItems] = useState<PredictionHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const [selected, setSelected] = useState<PredictionHistoryItem | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getPredictionHistory({
        search: search.trim() || undefined,
        risk_level: riskFilter || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      notify(
        err instanceof Error ? err.message : "Failed to load prediction history.",
        "error"
      );
    } finally {
      setLoading(false);
    }
  }, [search, riskFilter, sortBy, sortDir, page, notify]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleSort = (colKey: string) => {
    if (sortBy === colKey) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(colKey);
      setSortDir("desc");
    }
    setPage(1);
  };

  const columns: Column<PredictionHistoryItem>[] = [
    {
      key: "student_code",
      header: "Student ID",
      sortKey: "student_code",
      render: (r) => (
        <span className="font-mono text-xs font-semibold text-[var(--primary)]">
          {r.student_code}
        </span>
      ),
    },
    {
      key: "student_name",
      header: "Student",
      sortKey: "student_name",
      render: (r) => (
        <div>
          <p className="font-medium text-[var(--text-primary)]">{r.student_name}</p>
          {r.department && (
            <p className="text-xs text-[var(--text-muted)]">{r.department}</p>
          )}
        </div>
      ),
    },
    {
      key: "risk_score",
      header: "Probability",
      sortKey: "risk_score",
      render: (r) => (
        <span className="tabular-nums font-semibold">
          {(r.risk_score * 100).toFixed(2)}%
        </span>
      ),
    },
    {
      key: "risk_level",
      header: "Risk Level",
      sortKey: "risk_level",
      render: (r) => <Badge label={r.risk_level} level={riskBadge(r.risk_level)} />,
    },
    {
      key: "model_version",
      header: "Model Version",
      render: (r) => (
        <span className="text-xs text-[var(--text-secondary)]">{r.model_version}</span>
      ),
    },
    {
      key: "created_at",
      header: "Timestamp",
      sortKey: "created_at",
      render: (r) => (
        <span className="tabular-nums text-xs text-[var(--text-muted)]">
          {r.created_at}
        </span>
      ),
    },
    {
      key: "actions",
      header: "Details",
      align: "right",
      render: (r) => (
        <Button
          size="sm"
          variant="ghost"
          onClick={() => setSelected(r)}
          aria-label={`View prediction ${r.id}`}
        >
          <Eye className="h-3.5 w-3.5" />
        </Button>
      ),
    },
  ];

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Prediction History
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Historical predictions are preserved in SQLite so progress and risk trends can be
            audited over time.
          </p>
        </div>

        <a
          href={getPredictionHistoryExportUrl({
            search: search.trim() || undefined,
            risk_level: riskFilter || undefined,
          })}
          className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-4 py-2 text-sm font-medium text-[var(--text-primary)] hover:opacity-90"
        >
          <Download className="h-4 w-4" />
          Export CSV
        </a>
      </header>

      <Card>
        <div className="grid gap-3 md:grid-cols-3">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            <Input
              aria-label="Search prediction history"
              placeholder="Search by student ID, name, or model version..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
            />
          </div>
          <Select
            aria-label="Filter by risk level"
            value={riskFilter}
            onChange={(e) => {
              setRiskFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Risk Levels</option>
            <option value="High">High Risk</option>
            <option value="Medium">Medium Risk</option>
            <option value="Low">Low Risk</option>
          </Select>
        </div>
      </Card>

      {loading ? (
        <Card>
          <Skeleton className="h-40 w-full" />
        </Card>
      ) : items.length === 0 && !search && !riskFilter ? (
        <EmptyState
          icon={<History className="h-5 w-5" />}
          title="No saved predictions yet"
          description="Run a dropout prediction linked to a registered student to begin recording historical assessments."
        />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={items}
            rowKey={(r) => r.id}
            sortBy={sortBy}
            sortDir={sortDir}
            onSort={handleSort}
          />

          <div className="flex items-center justify-between text-sm text-[var(--text-secondary)]">
            <span>
              Showing {items.length} of {total} record(s)
            </span>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <span className="tabular-nums text-xs">
                Page {page} of {totalPages}
              </span>
              <Button
                size="sm"
                variant="secondary"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}

      <Modal
        open={Boolean(selected)}
        title={
          selected
            ? `Prediction #${selected.id} — ${selected.student_name}`
            : "Prediction Details"
        }
        onClose={() => setSelected(null)}
      >
        {selected && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3 rounded-lg bg-[var(--surface-elevated)] p-3 text-xs">
              <div>
                <p className="text-[var(--text-muted)]">Student ID</p>
                <p className="font-semibold">{selected.student_code}</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Timestamp</p>
                <p className="font-semibold">{selected.created_at}</p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Dropout Probability</p>
                <p className="tabular-nums text-base font-bold">
                  {(selected.risk_score * 100).toFixed(2)}%
                </p>
              </div>
              <div>
                <p className="text-[var(--text-muted)]">Risk Level</p>
                <Badge
                  label={selected.risk_level}
                  level={riskBadge(selected.risk_level)}
                />
              </div>
            </div>

            {selected.details?.explanation && (
              <div className="space-y-1 text-xs text-[var(--text-secondary)]">
                <p className="font-semibold text-[var(--text-primary)]">Explanation</p>
                {selected.details.explanation.map((line, i) => (
                  <p key={i}>• {line}</p>
                ))}
              </div>
            )}

            {selected.details?.drivers_up && selected.details.drivers_up.length > 0 && (
              <p className="text-xs text-[var(--danger)]">
                Drivers increasing risk: {selected.details.drivers_up.join(", ")}
              </p>
            )}
            {selected.details?.drivers_down && selected.details.drivers_down.length > 0 && (
              <p className="text-xs text-[var(--success)]">
                Drivers lowering risk: {selected.details.drivers_down.join(", ")}
              </p>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
