import { History, Layers, User } from "lucide-react";

export type ModuleTab = "individual" | "bulk" | "history";

interface ModuleModeTabsProps {
  activeTab: ModuleTab;
  onChange: (tab: ModuleTab) => void;
  individualLabel?: string;
  bulkLabel?: string;
}

export default function ModuleModeTabs({
  activeTab,
  onChange,
  individualLabel = "Individual Entry",
  bulkLabel = "Bulk Upload",
}: ModuleModeTabsProps) {
  const tabs: Array<{ id: ModuleTab; label: string; icon: typeof User }> = [
    { id: "individual", label: individualLabel, icon: User },
    { id: "bulk", label: bulkLabel, icon: Layers },
    { id: "history", label: "Batch History", icon: History },
  ];

  return (
    <div
      role="tablist"
      aria-label="Processing mode"
      className="inline-flex flex-wrap gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-1"
    >
      {tabs.map((tab) => {
        const Icon = tab.icon;
        const selected = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={selected}
            onClick={() => onChange(tab.id)}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
              selected
                ? "bg-[var(--primary)] text-white shadow-sm"
                : "text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)] hover:text-[var(--text-primary)]"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}
