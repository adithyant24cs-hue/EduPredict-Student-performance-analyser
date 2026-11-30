export default function Topbar() {
  return (
    <header className="flex h-[68px] items-center justify-between border-b border-slate-800 bg-slate-950 px-6">
      <div>
        <p className="text-sm text-slate-400">Academic Intelligence Platform</p>
      </div>

      <div className="flex items-center gap-4">
        <span className="text-xs text-slate-400">Local application</span>
        <button aria-label="Notifications" className="text-slate-300">
          ♢
        </button>
        <div className="grid h-9 w-9 place-items-center rounded-full bg-blue-600 font-semibold text-white">
          A
        </div>
      </div>
    </header>
  );
}
