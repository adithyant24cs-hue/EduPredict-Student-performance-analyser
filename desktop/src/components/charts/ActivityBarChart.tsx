import type { ActivityPoint } from "../../services/api";

export default function ActivityBarChart({ data }: { data: ActivityPoint[] }) {
  if (!data.length) {
    return (
      <div className="flex h-44 items-center justify-center rounded-lg border border-dashed border-[var(--border)] text-sm text-[var(--text-muted)]">
        No prediction activity recorded in this period.
      </div>
    );
  }

  const maxCount = Math.max(...data.map((d) => d.predictions), 1);

  return (
    <div className="space-y-3">
      <div className="flex h-44 items-end gap-2 pt-4">
        {data.map((point) => {
          const totalHeight = Math.max(8, Math.round((point.predictions / maxCount) * 100));
          const highRatio =
            point.predictions > 0 ? (point.high_risk / point.predictions) * 100 : 0;
          const avgPct =
            point.avg_probability != null
              ? `${(point.avg_probability * 100).toFixed(1)}%`
              : "N/A";
          return (
            <div
              key={point.date}
              className="group relative flex h-full flex-1 flex-col items-center justify-end"
              title={`${point.date}: ${point.predictions} prediction(s), ${point.high_risk} high risk, avg ${avgPct}`}
            >
              <span className="tabular-nums mb-1 text-[10px] font-semibold text-[var(--text-muted)] opacity-0 transition-opacity group-hover:opacity-100">
                {point.predictions}
              </span>
              <div
                className="relative w-full max-w-[34px] overflow-hidden rounded-t-md bg-[var(--primary)] transition-all duration-300"
                style={{ height: `${totalHeight}%` }}
              >
                {point.high_risk > 0 && (
                  <div
                    className="absolute bottom-0 left-0 right-0 bg-[var(--danger)]"
                    style={{ height: `${highRatio}%` }}
                  />
                )}
              </div>
              <span className="mt-1.5 truncate text-[10px] text-[var(--text-muted)]">
                {point.date.slice(5)}
              </span>
            </div>
          );
        })}
      </div>

      <div className="flex items-center justify-end gap-4 text-xs text-[var(--text-muted)]">
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-[var(--primary)]" />
          All predictions
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-[var(--danger)]" />
          High-risk predictions
        </span>
      </div>
    </div>
  );
}
