export type PageId =
  | "dashboard"
  | "students"
  | "pdf-intelligence"
  | "datasets"
  | "analytics"
  | "dropout-prediction"
  | "academic-prediction"
  | "ai-insights"
  | "prediction-history"
  | "reports"
  | "model-performance"
  | "notifications"
  | "settings"
  | "about";

export interface NavItem {
  id: PageId;
  label: string;
  group: "Overview" | "Data & Ingestion" | "Prediction & Intelligence" | "System";
  subtitle: string;
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    group: "Overview",
    subtitle: "Academic intelligence and institutional risk overview",
  },
  {
    id: "students",
    label: "Student Management",
    group: "Overview",
    subtitle: "Register, search, edit, and manage student profiles",
  },
  {
    id: "pdf-intelligence",
    label: "PDF Intelligence",
    group: "Data & Ingestion",
    subtitle: "Extract, validate, and import student marksheets from PDFs",
  },
  {
    id: "datasets",
    label: "Dataset Management",
    group: "Data & Ingestion",
    subtitle: "Upload, profile, validate, and manage tabular datasets",
  },
  {
    id: "analytics",
    label: "Student Analytics",
    group: "Data & Ingestion",
    subtitle: "Subject marks, semester trends, and cohort comparisons",
  },
  {
    id: "dropout-prediction",
    label: "Dropout Prediction",
    group: "Prediction & Intelligence",
    subtitle: "Estimate dropout risk using the validated sem1 model",
  },
  {
    id: "academic-prediction",
    label: "Academic Prediction",
    group: "Prediction & Intelligence",
    subtitle: "Forecast final academic grades and performance bands",
  },
  {
    id: "ai-insights",
    label: "AI Insights",
    group: "Prediction & Intelligence",
    subtitle: "Explainable risk indicators, patterns, and study plans",
  },
  {
    id: "prediction-history",
    label: "Prediction History",
    group: "Prediction & Intelligence",
    subtitle: "Audit saved prediction records across students and models",
  },
  {
    id: "reports",
    label: "Reports",
    group: "Prediction & Intelligence",
    subtitle: "Generate downloadable PDF and CSV analytical reports",
  },
  {
    id: "model-performance",
    label: "Model Performance",
    group: "Prediction & Intelligence",
    subtitle: "Inspect test metrics, ROC curves, confusion matrices, and features",
  },
  {
    id: "notifications",
    label: "Notifications",
    group: "System",
    subtitle: "Risk alerts, import results, and system events",
  },
  {
    id: "settings",
    label: "Settings",
    group: "System",
    subtitle: "Theme, thresholds, storage, and privacy preferences",
  },
  {
    id: "about",
    label: "About EduPredict",
    group: "System",
    subtitle: "Methodology, datasets, research references, and disclaimers",
  },
];
