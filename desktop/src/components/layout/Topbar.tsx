import { useEffect, useState } from "react";
import { Bell, Menu, Moon, Sun } from "lucide-react";
import { useTheme } from "../../context/ThemeContext";
import { getHealth } from "../../services/api";
import { NAV_ITEMS, type PageId } from "../../types/navigation";

type Props = {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  onOpenMobileMenu: () => void;
  unreadNotifications?: number;
};

export default function Topbar({
  activePage,
  onNavigate,
  onOpenMobileMenu,
  unreadNotifications = 0,
}: Props) {
  const { theme, toggleTheme } = useTheme();
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const res = await getHealth();
        if (active) setBackendOnline(res.status === "healthy");
      } catch {
        if (active) setBackendOnline(false);
      }
    };
    void check();
    const timer = window.setInterval(check, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const current = NAV_ITEMS.find((item) => item.id === activePage) ?? NAV_ITEMS[0];

  return (
    <header className="flex h-[var(--topbar-height)] items-center justify-between gap-4 border-b border-[var(--border)] bg-[var(--sidebar)] px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="rounded-lg p-2 text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)] lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="min-w-0">
          <p className="text-xs font-medium text-[var(--text-muted)]">
            EduPredict / {current.group}
          </p>
          <p className="truncate text-sm font-semibold text-[var(--text-primary)]">
            {current.label}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <span
          title="Local FastAPI backend connection status"
          className="hidden items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1 text-xs font-medium text-[var(--text-secondary)] sm:inline-flex"
        >
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline === true
                ? "bg-[var(--success)]"
                : backendOnline === false
                ? "bg-[var(--danger)]"
                : "bg-[var(--warning)]"
            }`}
          />
          {backendOnline === true
            ? "Local API Connected"
            : backendOnline === false
            ? "API Offline"
            : "Checking API..."}
        </span>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 text-[var(--text-secondary)] transition-colors hover:bg-[var(--surface-elevated)] hover:text-[var(--text-primary)]"
        >
          {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>

        <button
          type="button"
          onClick={() => onNavigate("notifications")}
          aria-label="Notifications"
          title="Notifications"
          className="relative rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 text-[var(--text-secondary)] transition-colors hover:bg-[var(--surface-elevated)] hover:text-[var(--text-primary)]"
        >
          <Bell className="h-4 w-4" />
          {unreadNotifications > 0 && (
            <span className="absolute -right-1 -top-1 grid h-4 min-w-[16px] place-items-center rounded-full bg-[var(--danger)] px-1 text-[10px] font-bold text-white">
              {unreadNotifications > 99 ? "99+" : unreadNotifications}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => onNavigate("about")}
          title="About EduPredict"
          className="grid h-9 w-9 place-items-center rounded-full bg-[var(--primary)] text-sm font-semibold text-white transition-opacity hover:opacity-90"
        >
          EP
        </button>
      </div>
    </header>
  );
}
