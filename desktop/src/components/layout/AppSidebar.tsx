import {
  Activity,
  AlertTriangle,
  Award,
  BarChart3,
  Bell,
  Database,
  FileSpreadsheet,
  FileText,
  GraduationCap,
  History,
  Info,
  LayoutDashboard,
  Settings,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import type { ComponentType } from "react";
import { NAV_ITEMS, type PageId } from "../../types/navigation";

const ICONS: Record<PageId, ComponentType<{ className?: string }>> = {
  dashboard: LayoutDashboard,
  students: Users,
  "pdf-intelligence": FileText,
  datasets: Database,
  analytics: BarChart3,
  "dropout-prediction": AlertTriangle,
  "academic-prediction": GraduationCap,
  "ai-insights": Sparkles,
  "prediction-history": History,
  reports: FileSpreadsheet,
  "model-performance": Award,
  notifications: Bell,
  settings: Settings,
  about: Info,
};

const GROUPS: Array<(typeof NAV_ITEMS)[number]["group"]> = [
  "Overview",
  "Data & Ingestion",
  "Prediction & Intelligence",
  "System",
];

type Props = {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
};

export default function AppSidebar({
  activePage,
  onNavigate,
  mobileOpen = false,
  onCloseMobile,
}: Props) {
  const handleSelect = (page: PageId) => {
    onNavigate(page);
    onCloseMobile?.();
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[var(--sidebar-width)] shrink-0 flex-col border-r border-[var(--border)] bg-[var(--sidebar)] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-[var(--topbar-height)] items-center justify-between border-b border-[var(--border)] px-5">
          <div className="flex items-center gap-2.5">
            <div className="grid h-8 w-8 place-items-center rounded-lg bg-[var(--primary)] text-white">
              <Activity className="h-4 w-4" />
            </div>
            <div>
              <span className="block text-base font-bold leading-tight text-[var(--text-primary)]">
                EduPredict
              </span>
              <p className="text-[10px] font-medium uppercase tracking-widest text-[var(--text-muted)]">
                Student Analytics
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-lg p-1 text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)] lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav
          aria-label="Main navigation"
          className="flex-1 space-y-5 overflow-y-auto px-3 py-4"
        >
          {GROUPS.map((group) => {
            const items = NAV_ITEMS.filter((item) => item.group === group);
            return (
              <div key={group}>
                <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  {group}
                </p>
                <div className="space-y-0.5">
                  {items.map((item) => {
                    const Icon = ICONS[item.id];
                    const active = item.id === activePage;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleSelect(item.id)}
                        aria-current={active ? "page" : undefined}
                        className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                          active
                            ? "bg-[var(--primary-soft)] text-[var(--primary)]"
                            : "text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)] hover:text-[var(--text-primary)]"
                        }`}
                      >
                        <Icon className="h-4 w-4 shrink-0" />
                        <span className="truncate">{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>

        <div className="border-t border-[var(--border)] px-4 py-3 text-xs text-[var(--text-muted)]">
          <p className="font-medium text-[var(--text-secondary)]">Local Workspace</p>
          <p className="mt-0.5">All student data stays on this PC</p>
        </div>
      </aside>
    </>
  );
}
