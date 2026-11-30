import type { ReactNode } from "react";

type Props = {
  title: string;
  value: string | number;
  description?: string;
  icon?: ReactNode;
  tone?: "default" | "success" | "warning" | "danger" | "primary";
};

const toneStyles: Record<NonNullable<Props["tone"]>, string> = {
  default: "text-[var(--text-secondary)] bg-[var(--surface-elevated)]",
  primary: "text-[var(--primary)] bg-[var(--primary-soft)]",
  success: "text-[var(--success)] bg-[var(--success-soft)]",
  warning: "text-[var(--warning)] bg-[var(--warning-soft)]",
  danger: "text-[var(--danger)] bg-[var(--danger-soft)]",
};

export default function StatCard({
  title,
  value,
  description,
  icon,
  tone = "default",
}: Props) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-[var(--shadow-sm)] transition-colors">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-[var(--text-secondary)]">{title}</p>
        {icon && (
          <div className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg ${toneStyles[tone]}`}>
            {icon}
          </div>
        )}
      </div>
      <h2 className="tabular-nums mt-2 text-3xl font-bold text-[var(--text-primary)]">{value}</h2>
      {description && (
        <p className="mt-2 text-xs text-[var(--text-muted)]">{description}</p>
      )}
    </div>
  );
}
