import { useEffect, useState, type FormEvent } from "react";
import { RotateCcw, Save, ShieldCheck } from "lucide-react";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import Input from "../components/ui/Input";
import Select from "../components/ui/Select";
import { Skeleton } from "../components/ui/Skeleton";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import {
  getSettings,
  updateSettings,
  type SettingsResponse,
} from "../services/api";

export default function Settings() {
  const { theme, setTheme } = useTheme();
  const { notify } = useToast();

  const [data, setData] = useState<SettingsResponse | null>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await getSettings();
        if (!active) return;
        setData(res);
        setForm(res.settings);
      } catch (err) {
        notify(err instanceof Error ? err.message : "Failed to load settings.", "error");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [notify]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await updateSettings({ ...form, theme });
      setData(updated);
      setForm(updated.settings);
      notify("Settings saved to local SQLite database.", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save settings.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    if (!data?.defaults) return;
    setSaving(true);
    try {
      const updated = await updateSettings(data.defaults);
      setData(updated);
      setForm(updated.settings);
      setTheme(updated.settings.theme === "light" ? "light" : "dark");
      notify("Restored default settings.", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Reset failed.", "error");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <Skeleton className="h-64 w-full" />;
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">Settings</h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Application preferences, academic thresholds, notifications, and local storage
            diagnostics.
          </p>
        </div>

        <Button variant="secondary" size="sm" onClick={() => void handleReset()}>
          <RotateCcw className="h-3.5 w-3.5" />
          Reset Defaults
        </Button>
      </header>

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={(e) => void handleSave(e)} className="space-y-5 lg:col-span-2">
          <Card>
            <h2 className="mb-4 text-base font-semibold">Appearance &amp; Theme</h2>
            <div className="max-w-xs">
              <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                Color Theme
              </label>
              <Select
                value={theme}
                onChange={(e) => {
                  const next = e.target.value === "light" ? "light" : "dark";
                  setTheme(next);
                  setForm((f) => ({ ...f, theme: next }));
                }}
              >
                <option value="dark">Dark Navy (Default)</option>
                <option value="light">Light Crisp</option>
              </Select>
            </div>
          </Card>

          <Card>
            <h2 className="mb-4 text-base font-semibold">
              Academic Performance Thresholds
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              {[
                ["pass_percentage", "Pass Percentage (%)"],
                ["weak_threshold", "Weak Subject Threshold (%)"],
                ["good_threshold", "Good Performance Threshold (%)"],
                ["required_attendance", "Required Attendance (%)"],
                ["gpa_scale", "GPA / CGPA Scale"],
                ["study_hours", "Default Weekly Study Hours"],
              ].map(([key, label]) => (
                <div key={key}>
                  <label className="mb-1 block text-xs font-semibold text-[var(--text-secondary)]">
                    {label}
                  </label>
                  <Input
                    type="number"
                    step="any"
                    value={form[key] ?? ""}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, [key]: e.target.value }))
                    }
                  />
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="mb-4 text-base font-semibold">
              Notification &amp; AI Preferences
            </h2>
            <div className="space-y-3 text-sm">
              {[
                ["notify_high_risk", "Notify when a High-Risk dropout prediction is saved"],
                ["notify_registrations", "Notify when a new student is registered"],
                ["notify_imports", "Notify when PDF or dataset imports complete/fail"],
              ].map(([key, label]) => (
                <label key={key} className="flex items-center gap-2.5">
                  <input
                    type="checkbox"
                    checked={form[key] === "true"}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        [key]: e.target.checked ? "true" : "false",
                      }))
                    }
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
            <p className="mt-4 text-xs text-[var(--text-muted)]">
              External LLM integration is off by default; no student records leave your device
              unless explicitly configured via environment variables.
            </p>
          </Card>

          <div className="flex justify-end">
            <Button type="submit" disabled={saving}>
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Settings"}
            </Button>
          </div>
        </form>

        {/* Storage & Privacy */}
        <div className="space-y-5">
          <Card>
            <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
              <ShieldCheck className="h-4 w-4 text-[var(--success)]" />
              Local Data &amp; Privacy
            </h2>
            {data && (
              <div className="space-y-2 text-xs text-[var(--text-secondary)]">
                <p>
                  <strong>Storage mode:</strong> Local-only SQLite (
                  {data.storage.database_filename})
                </p>
                <p>
                  <strong>Database size:</strong> {data.storage.database_size_kb} KB
                </p>
                <p>
                  <strong>Registered students:</strong> {data.storage.students_count}
                </p>
                <p>
                  <strong>Saved predictions:</strong> {data.storage.predictions_count}
                </p>
                <p>
                  <strong>Uploaded PDFs:</strong> {data.storage.uploaded_documents_count}
                </p>
                <p className="pt-2 text-[var(--text-muted)]">
                  App version {data.application.version} · Model:{" "}
                  {data.application.primary_model} ({data.application.feature_set})
                </p>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
