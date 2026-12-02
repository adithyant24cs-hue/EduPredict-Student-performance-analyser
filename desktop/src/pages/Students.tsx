import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  BarChart3,
  Download,
  Edit3,
  Eye,
  Plus,
  Search,
  Trash2,
  Users,
} from "lucide-react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import DataTable, { type Column } from "../components/ui/DataTable";
import EmptyState from "../components/ui/EmptyState";
import Input from "../components/ui/Input";
import Modal from "../components/ui/Modal";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import {
  createStudent,
  deleteAllStudents,
  deleteStudent,
  getStudentDetail,
  getStudents,
  getStudentsExportUrl,
  updateStudent,
  type Student,
  type StudentDetailResponse,
} from "../services/api";
import type { PageId } from "../types/navigation";

const PAGE_SIZE = 10;

function riskLevelToBadge(level?: string | null): "low" | "medium" | "high" | "neutral" {
  if (level === "Low") return "low";
  if (level === "Medium") return "medium";
  if (level === "High") return "high";
  return "neutral";
}

export default function Students({
  onNavigate,
}: {
  onNavigate?: (page: PageId, studentId?: number) => void;
}) {
  const { notify } = useToast();

  const [students, setStudents] = useState<Student[]>([]);
  const [total, setTotal] = useState(0);
  const [departments, setDepartments] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [semesterFilter, setSemesterFilter] = useState("");
  const [sortBy, setSortBy] = useState("id");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  // Form Modal
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Student | null>(null);
  const [formState, setFormState] = useState({
    student_id: "",
    student_name: "",
    department: "",
    semester: "",
    email: "",
  });
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Profile Modal
  const [profileOpen, setProfileOpen] = useState(false);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profile, setProfile] = useState<StudentDetailResponse | null>(null);

  // Delete Confirmation
  const [deleteTarget, setDeleteTarget] = useState<Student | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteAllOpen, setDeleteAllOpen] = useState(false);
  const [deletingAll, setDeletingAll] = useState(false);

  const fetchStudents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getStudents({
        search: search.trim() || undefined,
        department: departmentFilter || undefined,
        semester: semesterFilter ? Number(semesterFilter) : undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      });
      setStudents(res.items);
      setTotal(res.total);
      setDepartments(res.departments ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load students.");
    } finally {
      setLoading(false);
    }
  }, [search, departmentFilter, semesterFilter, sortBy, sortDir, page]);

  useEffect(() => {
    void fetchStudents();
  }, [fetchStudents]);

  const handleSort = (colKey: string) => {
    if (sortBy === colKey) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(colKey);
      setSortDir("asc");
    }
    setPage(1);
  };

  const openCreateModal = () => {
    setEditing(null);
    setFormState({
      student_id: "",
      student_name: "",
      department: "",
      semester: "",
      email: "",
    });
    setFormError(null);
    setFormOpen(true);
  };

  const openEditModal = (st: Student) => {
    setEditing(st);
    setFormState({
      student_id: st.student_id,
      student_name: st.student_name,
      department: st.department ?? "",
      semester: st.semester != null ? String(st.semester) : "",
      email: st.email ?? "",
    });
    setFormError(null);
    setFormOpen(true);
  };

  const openProfile = async (st: Student) => {
    setProfileOpen(true);
    setProfileLoading(true);
    setProfile(null);
    try {
      const detail = await getStudentDetail(st.id);
      setProfile(detail);
    } catch (err) {
      notify(
        err instanceof Error ? err.message : "Unable to load student profile.",
        "error"
      );
      setProfileOpen(false);
    } finally {
      setProfileLoading(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const code = formState.student_id.trim();
    const name = formState.student_name.trim();
    if (!code || !name) {
      setFormError("Student ID and Student Name are required.");
      return;
    }

    let semesterNum: number | null = null;
    if (formState.semester.trim()) {
      semesterNum = Number(formState.semester);
      if (!Number.isInteger(semesterNum) || semesterNum < 1 || semesterNum > 12) {
        setFormError("Semester must be a whole number between 1 and 12.");
        return;
      }
    }

    const emailTrim = formState.email.trim();
    if (emailTrim && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailTrim)) {
      setFormError("Please enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        student_id: code,
        student_name: name,
        department: formState.department.trim() || null,
        semester: semesterNum,
        email: emailTrim || null,
      };
      if (editing) {
        await updateStudent(editing.id, payload);
        notify(`Updated ${name} (${code}).`, "success");
      } else {
        await createStudent(payload);
        notify(`Registered ${name} (${code}).`, "success");
      }
      setFormOpen(false);
      await fetchStudents();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteStudent(deleteTarget.id);
      notify(`Deleted student ${deleteTarget.student_id}.`, "success");
      setDeleteTarget(null);
      await fetchStudents();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Delete failed.", "error");
    } finally {
      setDeleting(false);
    }
  };

  const handleConfirmDeleteAll = async () => {
    setDeletingAll(true);
    try {
      const res = await deleteAllStudents();
      notify(res.message, "success");
      setDeleteAllOpen(false);
      setPage(1);
      await fetchStudents();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Delete all failed.", "error");
    } finally {
      setDeletingAll(false);
    }
  };

  const exportUrl = getStudentsExportUrl({
    search: search.trim() || undefined,
    department: departmentFilter || undefined,
    semester: semesterFilter ? Number(semesterFilter) : undefined,
  });

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const columns: Column<Student>[] = [
    {
      key: "student_id",
      header: "Student ID",
      sortKey: "student_id",
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-[var(--primary)]">
          {row.student_id}
        </span>
      ),
    },
    {
      key: "student_name",
      header: "Name",
      sortKey: "student_name",
      render: (row) => (
        <div>
          <p className="font-medium text-[var(--text-primary)]">{row.student_name}</p>
          {row.email && (
            <p className="text-xs text-[var(--text-muted)]">{row.email}</p>
          )}
        </div>
      ),
    },
    {
      key: "department",
      header: "Department",
      sortKey: "department",
      render: (row) => (
        <span className="text-[var(--text-secondary)]">
          {row.department || "—"}
        </span>
      ),
    },
    {
      key: "semester",
      header: "Semester",
      sortKey: "semester",
      render: (row) => (
        <span className="tabular-nums text-[var(--text-secondary)]">
          {row.semester != null ? `Sem ${row.semester}` : "—"}
        </span>
      ),
    },
    {
      key: "risk",
      header: "Latest Risk",
      sortKey: "risk_score",
      render: (row) =>
        row.latest_risk_level ? (
          <div className="flex items-center gap-2">
            <Badge
              label={row.latest_risk_level}
              level={riskLevelToBadge(row.latest_risk_level)}
            />
            {row.latest_risk_score != null && (
              <span className="tabular-nums text-xs text-[var(--text-muted)]">
                {(row.latest_risk_score * 100).toFixed(1)}%
              </span>
            )}
          </div>
        ) : (
          <Badge label="Not assessed" level="neutral" />
        ),
    },
    {
      key: "records",
      header: "Records",
      render: (row) => (
        <span className="tabular-nums text-xs text-[var(--text-secondary)]">
          {row.records_count ?? 0} marks · {row.predictions_count ?? 0} pred
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <div className="flex justify-end gap-1.5">
          <Button
            size="sm"
            variant="ghost"
            onClick={() => void openProfile(row)}
            title="View student profile"
            aria-label={`View profile for ${row.student_name}`}
          >
            <Eye className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => openEditModal(row)}
            title="Edit student"
            aria-label={`Edit ${row.student_name}`}
          >
            <Edit3 className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setDeleteTarget(row)}
            title="Delete student"
            aria-label={`Delete ${row.student_name}`}
            className="text-[var(--danger)] hover:text-[var(--danger)]"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Student Management
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Register students, manage profiles, filter cohorts, and export rosters.
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <a
            href={exportUrl}
            download="edupredict_students.csv"
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-elevated)] px-4 py-2 text-sm font-medium text-[var(--text-primary)] hover:opacity-90"
          >
            <Download className="h-4 w-4" />
            Export CSV
          </a>
          <Button
            variant="danger"
            onClick={() => setDeleteAllOpen(true)}
            disabled={total === 0 || deletingAll}
          >
            <Trash2 className="h-4 w-4" />
            Delete All
          </Button>
          <Button onClick={openCreateModal}>
            <Plus className="h-4 w-4" />
            Add Student
          </Button>
        </div>
      </header>

      <Card>
        <div className="grid gap-3 md:grid-cols-4">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            <Input
              aria-label="Search students"
              placeholder="Search by Student ID, name, email, or department..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
            />
          </div>

          <Select
            aria-label="Filter by department"
            value={departmentFilter}
            onChange={(e) => {
              setDepartmentFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Departments</option>
            {departments.map((dept) => (
              <option key={dept} value={dept}>
                {dept}
              </option>
            ))}
          </Select>

          <div className="flex gap-2">
            <Select
              aria-label="Filter by semester"
              value={semesterFilter}
              onChange={(e) => {
                setSemesterFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Semesters</option>
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((sem) => (
                <option key={sem} value={sem}>
                  Semester {sem}
                </option>
              ))}
            </Select>

            {(search || departmentFilter || semesterFilter) && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSearch("");
                  setDepartmentFilter("");
                  setSemesterFilter("");
                  setPage(1);
                }}
              >
                Clear
              </Button>
            )}
          </div>
        </div>
      </Card>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[var(--danger)]/40 bg-[var(--danger-soft)] p-4 text-sm text-[var(--danger)]"
        >
          {error}
        </div>
      )}

      {loading ? (
        <Card>
          <div className="space-y-3">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        </Card>
      ) : students.length === 0 && !search && !departmentFilter && !semesterFilter ? (
        <EmptyState
          icon={<Users className="h-5 w-5" />}
          title="No students registered yet"
          description="Add your first student record manually or import marksheets via PDF Intelligence."
          action={
            <Button onClick={openCreateModal}>
              <Plus className="h-4 w-4" />
              Register First Student
            </Button>
          }
        />
      ) : (
        <>
          <DataTable
            columns={columns}
            rows={students}
            rowKey={(r) => r.id}
            sortBy={sortBy}
            sortDir={sortDir}
            onSort={handleSort}
            emptyMessage="No students match your current search or filter criteria."
          />

          <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-[var(--text-secondary)]">
            <span>
              Showing {students.length} of {total} student(s)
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

      {/* Add / Edit Modal */}
      <Modal
        open={formOpen}
        title={editing ? "Edit Student" : "Register New Student"}
        onClose={() => setFormOpen(false)}
      >
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          {formError && (
            <div
              role="alert"
              className="rounded-lg border border-[var(--danger)]/40 bg-[var(--danger-soft)] px-3 py-2 text-xs text-[var(--danger)]"
            >
              {formError}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Student ID / USN *
            </label>
            <Input
              required
              placeholder="e.g., 1SI23CS045"
              value={formState.student_id}
              onChange={(e) =>
                setFormState((s) => ({ ...s, student_id: e.target.value }))
              }
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Full Name *
            </label>
            <Input
              required
              placeholder="e.g., Asha Rao"
              value={formState.student_name}
              onChange={(e) =>
                setFormState((s) => ({ ...s, student_name: e.target.value }))
              }
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                Department
              </label>
              <Input
                placeholder="e.g., Computer Science"
                value={formState.department}
                onChange={(e) =>
                  setFormState((s) => ({ ...s, department: e.target.value }))
                }
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                Semester (1–12)
              </label>
              <Input
                type="number"
                min={1}
                max={12}
                placeholder="e.g., 3"
                value={formState.semester}
                onChange={(e) =>
                  setFormState((s) => ({ ...s, semester: e.target.value }))
                }
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
              Email (optional)
            </label>
            <Input
              type="email"
              placeholder="student@institution.edu"
              value={formState.email}
              onChange={(e) =>
                setFormState((s) => ({ ...s, email: e.target.value }))
              }
            />
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <Button
              variant="secondary"
              onClick={() => setFormOpen(false)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting
                ? "Saving..."
                : editing
                ? "Save Changes"
                : "Register Student"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Profile Modal */}
      <Modal
        open={profileOpen}
        title={profile ? `${profile.student.student_name} (${profile.student.student_id})` : "Student Profile"}
        onClose={() => setProfileOpen(false)}
        maxWidthClass="max-w-2xl"
      >
        {profileLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-28 w-full" />
          </div>
        ) : profile ? (
          <div className="space-y-5">
            <div className="grid gap-3 rounded-lg bg-[var(--surface-elevated)] p-4 text-sm sm:grid-cols-2">
              <div>
                <p className="text-xs text-[var(--text-muted)]">Department</p>
                <p className="font-medium">{profile.student.department || "Not specified"}</p>
              </div>
              <div>
                <p className="text-xs text-[var(--text-muted)]">Semester</p>
                <p className="font-medium">
                  {profile.student.semester != null
                    ? `Semester ${profile.student.semester}`
                    : "Not specified"}
                </p>
              </div>
              <div>
                <p className="text-xs text-[var(--text-muted)]">Email</p>
                <p className="font-medium">{profile.student.email || "Not provided"}</p>
              </div>
              <div>
                <p className="text-xs text-[var(--text-muted)]">Latest Dropout Risk</p>
                {profile.latest_prediction ? (
                  <div className="mt-0.5 flex items-center gap-2">
                    <Badge
                      label={profile.latest_prediction.risk_level}
                      level={riskLevelToBadge(profile.latest_prediction.risk_level)}
                    />
                    <span className="tabular-nums text-xs font-semibold">
                      {(profile.latest_prediction.risk_score * 100).toFixed(2)}%
                    </span>
                  </div>
                ) : (
                  <p className="text-xs text-[var(--text-muted)]">No prediction yet</p>
                )}
              </div>
            </div>

            <div>
              <h3 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
                Academic Records ({profile.academic_records.length})
              </h3>
              {profile.academic_records.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">
                  No subject marks stored for this student yet.
                </p>
              ) : (
                <div className="max-h-44 overflow-y-auto rounded-lg border border-[var(--border)]">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[var(--surface-elevated)] text-[var(--text-secondary)]">
                      <tr>
                        <th className="px-3 py-2">Sem</th>
                        <th className="px-3 py-2">Subject</th>
                        <th className="px-3 py-2">Marks</th>
                        <th className="px-3 py-2">Attendance</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {profile.academic_records.map((rec) => (
                        <tr key={rec.id}>
                          <td className="px-3 py-1.5">{rec.semester}</td>
                          <td className="px-3 py-1.5 font-medium">{rec.subject}</td>
                          <td className="tabular-nums px-3 py-1.5">
                            {rec.marks}
                            {rec.max_marks != null ? ` / ${rec.max_marks}` : ""}
                          </td>
                          <td className="tabular-nums px-3 py-1.5">
                            {rec.attendance != null ? `${rec.attendance}%` : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div>
              <h3 className="mb-2 text-sm font-semibold text-[var(--text-primary)]">
                Prediction History ({profile.predictions.length})
              </h3>
              {profile.predictions.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">
                  No prediction history recorded yet.
                </p>
              ) : (
                <div className="space-y-1.5">
                  {profile.predictions.slice(0, 5).map((pred) => (
                    <div
                      key={pred.id}
                      className="flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                    >
                      <span className="text-[var(--text-secondary)]">
                        {pred.created_at} · {pred.model_version}
                      </span>
                      <div className="flex items-center gap-2">
                        <span className="tabular-nums font-semibold">
                          {(pred.risk_score * 100).toFixed(2)}%
                        </span>
                        <Badge
                          label={pred.risk_level}
                          level={riskLevelToBadge(pred.risk_level)}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex flex-wrap justify-end gap-2 border-t border-[var(--border)] pt-3">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  const id = profile.student.id;
                  setProfileOpen(false);
                  onNavigate?.("analytics", id);
                }}
              >
                <BarChart3 className="h-3.5 w-3.5" />
                Open Analytics
              </Button>
              <Button
                size="sm"
                onClick={() => {
                  const id = profile.student.id;
                  setProfileOpen(false);
                  onNavigate?.("dropout-prediction", id);
                }}
              >
                <AlertTriangle className="h-3.5 w-3.5" />
                Run Prediction
              </Button>
            </div>
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Student Record"
        message={
          deleteTarget
            ? `Are you sure you want to delete ${deleteTarget.student_name} (${deleteTarget.student_id})? This also removes their stored academic records and prediction history.`
            : ""
        }
        confirmLabel="Delete Student"
        busy={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={deleteAllOpen}
        title="Delete All Students"
        message={`Are you sure you want to delete all ${total} registered student record(s)? This permanently deletes every student's academic records, predictions, and recommendations and cannot be undone.`}
        confirmLabel="Delete All Students"
        busy={deletingAll}
        onConfirm={() => void handleConfirmDeleteAll()}
        onCancel={() => setDeleteAllOpen(false)}
      />
    </div>
  );
}
