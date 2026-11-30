const navigation = [
  "Dashboard",
  "Student Management",
  "PDF Intelligence",
  "Dataset Management",
  "Student Analytics",
  "Dropout Prediction",
  "Academic Prediction",
  "AI Insights",
  "Prediction History",
  "Reports",
  "Model Performance",
  "Notifications",
  "Settings",
  "About EduPredict"
];

export default function AppSidebar() {
  return (
    <aside className="min-h-screen w-64 shrink-0 border-r border-slate-800 bg-slate-950 p-5">
      <div className="mb-8">
        <h1 className="text-xl font-bold text-blue-400">EduPredict</h1>
        <p className="mt-1 text-xs tracking-wider text-slate-500">
          STUDENT ANALYTICS
        </p>
      </div>

      <nav aria-label="Main navigation" className="space-y-2">
        {navigation.map((item, index) => (
          <button
            key={item}
            className={`block w-full rounded-lg px-3 py-2 text-left text-sm ${
              index === 0
                ? "bg-blue-600/20 text-blue-400"
                : "text-slate-400 hover:bg-slate-800 hover:text-white"
            }`}
          >
            {item}
          </button>
        ))}
      </nav>
    </aside>
  );
}
