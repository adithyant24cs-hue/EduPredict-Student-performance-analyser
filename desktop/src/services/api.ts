
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";

export interface DashboardSummary {
  total_students: number;
  total_predictions: number;
  students_with_predictions: number;
  high_risk_students: number;
  medium_risk_students: number;
  low_risk_students: number;
  average_dropout_probability: number | null;
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
  const response = await fetch(`${API_BASE_URL}/dashboard/summary`);

  if (!response.ok) {
    throw new Error(`Dashboard API failed: HTTP ${response.status}`);
  }

  return response.json() as Promise<DashboardSummary>;
}
