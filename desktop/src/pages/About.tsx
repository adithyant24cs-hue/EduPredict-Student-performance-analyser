import { useEffect, useState } from "react";
import { BookOpen, Cpu, Database, ShieldAlert } from "lucide-react";
import Badge from "../components/ui/Badge";
import Card from "../components/ui/Card";
import { Skeleton } from "../components/ui/Skeleton";
import { useToast } from "../context/ToastContext";
import { getAbout, type AboutResponse } from "../services/api";

export default function About() {
  const { notify } = useToast();
  const [about, setAbout] = useState<AboutResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await getAbout();
        if (active) setAbout(res);
      } catch (err) {
        notify(err instanceof Error ? err.message : "Failed to load about info.", "error");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [notify]);

  if (loading || !about) {
    return <Skeleton className="h-64 w-full" />;
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">
            About {about.name}
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Student Performance Analysis and Dropout Prediction System
          </p>
        </div>
        <Badge label={`Version ${about.version}`} level="info" />
      </header>

      <Card>
        <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
          {about.summary}
        </p>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
            <Cpu className="h-4 w-4 text-[var(--primary)]" />
            Technology Stack
          </h2>
          <div className="space-y-3 text-xs">
            {Object.entries(about.tech_stack).map(([layer, items]) => (
              <div key={layer}>
                <p className="mb-1 font-semibold uppercase text-[var(--text-muted)]">
                  {layer.replace("_", " & ")}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {items.map((item) => (
                    <Badge key={item} label={item} level="neutral" />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
            <Database className="h-4 w-4 text-[var(--accent)]" />
            Datasets Used
          </h2>
          <div className="space-y-3 text-xs">
            {about.datasets.map((ds) => (
              <div
                key={ds.name}
                className="rounded-lg border border-[var(--border)] bg-[var(--background)] p-3"
              >
                <p className="font-semibold text-[var(--text-primary)]">{ds.name}</p>
                <p className="mt-1 text-[var(--text-secondary)]">{ds.usage}</p>
                <p className="mt-1 text-[var(--text-muted)]">{ds.citation}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
          <BookOpen className="h-4 w-4 text-[var(--primary)]" />
          Research References
        </h2>
        <div className="space-y-3 text-xs">
          {about.research_references.map((ref) => (
            <div
              key={ref.doi}
              className="rounded-lg border border-[var(--border)] bg-[var(--background)] p-3"
            >
              <p className="font-semibold text-[var(--text-primary)]">
                {ref.title} ({ref.year})
              </p>
              <p className="mt-0.5 text-[var(--text-secondary)]">
                {ref.authors} — {ref.venue}
              </p>
              <p className="mt-0.5 text-[var(--primary)]">DOI: {ref.doi}</p>
              <p className="mt-1 text-[var(--text-muted)]">{ref.note}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
          <ShieldAlert className="h-4 w-4 text-[var(--warning)]" />
          Known Limitations &amp; Decision-Support Disclaimer
        </h2>
        <ul className="list-disc space-y-1.5 pl-5 text-xs text-[var(--text-secondary)]">
          {about.limitations.map((lim, i) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
