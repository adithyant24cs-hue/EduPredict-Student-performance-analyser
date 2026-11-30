type Props = {
  label: string;
  level: "low" | "medium" | "high";
};

const styles = {
  low: "bg-green-500/10 text-green-400",
  medium: "bg-amber-500/10 text-amber-400",
  high: "bg-red-500/10 text-red-400"
};

export default function Badge({ label, level }: Props) {
  return (
    <span className={`rounded-full px-3 py-1 text-xs font-semibold ${styles[level]}`}>
      {label}
    </span>
  );
}
