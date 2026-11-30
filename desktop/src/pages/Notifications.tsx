import { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, Trash2 } from "lucide-react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import EmptyState from "../components/ui/EmptyState";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import {
  clearAllNotifications,
  deleteNotification,
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  type NotificationItem,
} from "../services/api";

export default function Notifications({
  onUnreadChange,
}: {
  onUnreadChange?: (count: number) => void;
}) {
  const { notify } = useToast();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getNotifications(unreadOnly);
      setItems(res.items);
      setUnreadCount(res.unread_count);
      onUnreadChange?.(res.unread_count);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load notifications.", "error");
    } finally {
      setLoading(false);
    }
  }, [unreadOnly, notify, onUnreadChange]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleMarkRead = async (id: number) => {
    await markNotificationRead(id);
    await load();
  };

  const handleMarkAll = async () => {
    await markAllNotificationsRead();
    notify("All notifications marked as read.", "success");
    await load();
  };

  const handleDelete = async (id: number) => {
    await deleteNotification(id);
    await load();
  };

  const handleClearAll = async () => {
    await clearAllNotifications();
    notify("Cleared all notifications.", "info");
    await load();
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            Notifications
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            High-risk dropout alerts, new student registrations, and PDF/dataset import events
            ({unreadCount} unread).
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setUnreadOnly((v) => !v)}
          >
            {unreadOnly ? "Show All" : "Unread Only"}
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={unreadCount === 0}
            onClick={() => void handleMarkAll()}
          >
            <CheckCheck className="h-3.5 w-3.5" />
            Mark All Read
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={items.length === 0}
            onClick={() => void handleClearAll()}
          >
            Clear All
          </Button>
        </div>
      </header>

      {loading ? (
        <Skeleton className="h-48 w-full" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Bell className="h-5 w-5" />}
          title="No notifications"
          description="Alerts appear here when high-risk predictions are recorded, students register, or PDFs/datasets are imported."
        />
      ) : (
        <Card className="divide-y divide-[var(--border)] p-0">
          {items.map((n) => (
            <div
              key={n.id}
              className={`flex flex-wrap items-start justify-between gap-4 p-4 ${
                n.is_read ? "opacity-75" : "bg-[var(--primary-soft)]/30"
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-[var(--text-primary)]">
                    {n.title}
                  </span>
                  <Badge
                    label={n.severity}
                    level={
                      n.severity === "high"
                        ? "high"
                        : n.severity === "warning"
                        ? "medium"
                        : "info"
                    }
                  />
                  {!n.is_read && <Badge label="Unread" level="info" />}
                </div>
                <p className="text-sm text-[var(--text-secondary)]">{n.message}</p>
                <p className="text-xs text-[var(--text-muted)]">
                  {n.category} · {n.created_at}
                </p>
              </div>

              <div className="flex gap-1.5">
                {!n.is_read && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => void handleMarkRead(n.id)}
                  >
                    Mark read
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void handleDelete(n.id)}
                  aria-label="Delete notification"
                >
                  <Trash2 className="h-3.5 w-3.5 text-[var(--danger)]" />
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
