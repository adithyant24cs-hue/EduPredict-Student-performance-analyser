type Props = {
  label: string;
  level: "low" | "medium" | "high" | "info" | "neutral";
};

const styles: Record<Props["level"], string> = {
  low: "bg-[var(--success-soft)] text-[var(--success)]",
  medium: "bg-[var(--warning-soft)] text-[var(--warning)]",
  high: "bg-[var(--danger-soft)] text-[var(--danger)]",
  info: "bg-[var(--primary-soft)] text-[var(--primary)]",
  neutral: "bg-[var(--surface-elevated)] text-[var(--text-secondary)]",
};

export default function Badge({ label, level }: Props) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${styles[level]}`}
    >
      {label}
    </span>
  );
}
