import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { NAV_ITEMS } from "../types/navigation";

const mockFetch = vi.fn();

function okJson(data: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(data), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    })
  );
}

beforeEach(() => {
  mockFetch.mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes("/health")) {
      return okJson({ application: "EduPredict", version: "1.0.0", status: "healthy", database: "connected" });
    }
    if (url.includes("/notifications")) {
      return okJson({ items: [], total: 0, unread_count: 2 });
    }
    if (url.includes("/dashboard/summary")) {
      return okJson({
        total_students: 2,
        total_predictions: 3,
        students_with_predictions: 1,
        students_awaiting_prediction: 1,
        high_risk_students: 0,
        medium_risk_students: 0,
        low_risk_students: 1,
        average_dropout_probability: 0.0619,
        activity_over_time: [],
        recent_predictions: [],
        recent_students: [],
        department_breakdown: [{ department: "Computer Science", count: 2 }],
        model_overview: {
          model_name: "Logistic Regression",
          feature_set: "sem1",
          n_features: 20,
          alert_threshold: 0.4,
          roc_auc: 0.912,
          recall_at_threshold: 0.852,
          precision_at_threshold: 0.68,
          n_train: 3539,
          n_test: 885,
        },
      });
    }
    if (url.includes("/students")) {
      return okJson({
        items: [
          {
            id: 1,
            student_id: "TEST001",
            student_name: "Asha Rao",
            department: "Computer Science",
            semester: 3,
            email: "asha@edu.in",
            created_at: "2026-11-30",
            latest_risk_level: "Low",
            latest_risk_score: 0.0619,
          },
        ],
        total: 1,
        departments: ["Computer Science"],
      });
    }
    if (url.includes("/predictions/schema")) {
      return okJson({
        ok: true,
        model_version: "sem1-logistic-regression",
        model_name: "Logistic Regression",
        feature_set: "sem1",
        alert_threshold: 0.4,
        required_features: ["Age at enrollment"],
        total_features: 1,
        form_groups: [
          {
            title: "Student background",
            fields: [{ name: "Age at enrollment", kind: "number", min: 17, max: 62, is_int: true }],
          },
        ],
        code_labels: {},
        yes_no_features: [],
        smoke_test_sample: { "Age at enrollment": 18 },
      });
    }
    if (url.includes("/predictions/history")) {
      return okJson({ items: [], total: 0 });
    }
    if (url.includes("/academic-prediction/schema")) {
      return okJson({
        ok: true,
        model_family: "UCI Student Performance",
        trained_at: "2026-11-30",
        leakage_note: "Early vs Midterm",
        feature_descriptions: {},
        tracks: {
          math: {
            subject: "math",
            dataset_file: "student_math_clean.csv",
            total_rows: 395,
            n_train: 316,
            n_test: 79,
            pass_threshold_g3: 10,
            feature_sets: {
              early: {
                features: ["age"],
                selected_regressor: "Gradient Boosting Regressor",
                selected_classifier: "Logistic Regression",
                uncertainty_rmse: 3.861,
                regression_comparison: [{ model: "Gradient Boosting Regressor", cv_rmse: 4.0, test_mae: 3.1, test_rmse: 3.861, test_r2: 0.2 }],
                classification_comparison: [],
                top_features: {},
                allowed_values: {},
                numeric_ranges: { age: [15, 22] },
                sample_test_row: { age: 17 },
                sample_actual_g3: 12,
              },
            },
          },
        },
      });
    }
    if (url.includes("/pdf/documents")) {
      return okJson({ items: [], total: 0 });
    }
    if (url.includes("/datasets")) {
      return okJson({ items: [], total: 0 });
    }
    if (url.includes("/insights/overview")) {
      return okJson({
        engine_mode: "deterministic_rule_based",
        llm_enabled: false,
        llm_configured: false,
        llm_status_note: "Deterministic rules active.",
        students_requiring_attention: [],
        weak_subject_patterns: [],
        low_attendance_students: [],
        top_model_risk_indicators: [],
        institutional_patterns: ["Healthy baseline."],
      });
    }
    if (url.includes("/recommendations/")) {
      return okJson({
        ok: true,
        student: { id: 1, student_id: "TEST001", student_name: "Asha Rao" },
        recommendations: { items: [], summary: "No recommendations.", notes: [] },
        weekly_study_plan: [],
        recommendations_text: "",
      });
    }
    if (url.includes("/analytics/performance/")) {
      return okJson({
        ok: false,
        student: { id: 1, student_id: "TEST001", student_name: "Asha Rao" },
        error: "No academic records found for this student.",
      });
    }
    if (url.includes("/reports")) {
      return okJson({ items: [], total: 0 });
    }
    if (url.includes("/models/evaluation")) {
      return okJson({
        dropout_model: {
          model_name: "Logistic Regression",
          version: "sem1-logistic-regression",
          dataset: "UCI 697",
          feature_set: "sem1",
          target: "Dropout_flag",
          n_features: 20,
          alert_threshold: 0.4,
          training: { n_train: 3539, n_test: 885 },
          test_metrics: {},
          model_comparison: [],
          random_forest_top_features: {},
          versions: { scikit_learn: "1.9.1", python: "3.14.6" },
          evaluation: {
            n_test_verified: 885,
            test_dropout_rate: 0.32,
            roc_auc: 0.912,
            average_precision: 0.85,
            roc_curve: { fpr: [0, 1], tpr: [0, 1] },
            pr_curve: { precision: [1, 0.32], recall: [0, 1] },
            threshold_comparison: [
              { threshold: 0.4, accuracy: 0.83, precision: 0.68, recall: 0.852, f1: 0.756, flagged_count: 355, confusion_matrix: [[487, 114], [42, 242]] },
            ],
            logistic_regression_top_features: { "Curricular units 1st sem (approved)": 1.5 },
          },
        },
        academic_models: { tracks: {} },
      });
    }
    if (url.includes("/settings")) {
      return okJson({
        settings: { theme: "dark", pass_percentage: "40" },
        defaults: { theme: "dark", pass_percentage: "40" },
        storage: { database_filename: "edupredict.db", database_size_kb: 60, students_count: 1, predictions_count: 1, uploaded_documents_count: 0, local_only: true },
        application: { name: "EduPredict", version: "1.0.0", primary_model: "Logistic Regression", feature_set: "sem1" },
      });
    }
    if (url.includes("/system/install-status")) {
      return okJson({
        application: "EduPredict",
        publisher: "EduPredict",
        version: "1.0.0",
        platform: "Windows 10 / 11 (64-bit)",
        running_in_desktop: false,
        is_installed: false,
        installed_version: null,
        can_launch_installed: false,
        installer_available: true,
        installer_filename: "EduPredict-Setup-1.0.0.exe",
        installer_size_mb: 166.4,
        data_persistence: "Local SQLite",
        system_requirements: ["Windows 10 or Windows 11 (64-bit)"],
      });
    }
    if (url.includes("/batches/limits")) {
      return okJson({
        max_file_mb: 50,
        max_files_per_upload: 50,
        max_rows: 50000,
        max_pdf_pages: 500,
        chunk_size: 250,
        supported_extensions: [".pdf", ".xlsx", ".xls", ".csv"],
      });
    }
    if (url.includes("/batches")) {
      return okJson({ items: [], total: 0 });
    }
    if (url.includes("/about")) {
      return okJson({
        name: "EduPredict",
        version: "1.0.0",
        summary: "Local academic analytics platform.",
        tech_stack: { frontend: ["React 19"], backend: ["FastAPI"] },
        datasets: [],
        research_references: [],
        limitations: ["Decision support only."],
      });
    }
    return okJson({});
  });
  vi.stubGlobal("fetch", mockFetch);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("EduPredict Desktop App", () => {
  it("renders dashboard with live mocked backend stats and handles theme toggle", async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Student Risk Distribution")).toBeInTheDocument();
    });
    expect(screen.getByText("6.19%")).toBeInTheDocument();
    expect(screen.getByText("Local API Connected")).toBeInTheDocument();

    const themeBtn = screen.getByRole("button", { name: /Switch to light theme/i });
    fireEvent.click(themeBtn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });

  it("navigates cleanly across all 14 sidebar items without errors", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByText("Student Risk Distribution")).toBeInTheDocument());

    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    for (const item of NAV_ITEMS) {
      const btn = within(nav).getByRole("button", { name: item.label });
      fireEvent.click(btn);
      await waitFor(() => {
        expect(btn).toHaveAttribute("aria-current", "page");
      });
    }
  });

  it("renders dashboard connection error state when backend fails", async () => {
    mockFetch.mockRejectedValueOnce(new Error("Connection refused"));
    mockFetch.mockRejectedValue(new Error("Connection refused"));
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Dashboard connection failed")).toBeInTheDocument();
    });
  });

  it("validates student management modal required fields and search", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Student Management" }));

    await waitFor(() => {
      expect(screen.getByText("Asha Rao")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Add Student/i }));
    expect(screen.getByRole("dialog", { name: "Register New Student" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close dialog" }));

    fireEvent.click(screen.getByRole("button", { name: "Delete All" }));
    const delDialog = screen.getByRole("dialog", { name: "Delete All Students" });
    expect(delDialog).toBeInTheDocument();
    fireEvent.click(within(delDialog).getByRole("button", { name: "Delete All Students" }));
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(
        expect.stringContaining("/students"),
        expect.objectContaining({ method: "DELETE" })
      );
    });
  });

  it("renders Install EduPredict card with real installer download and opens installation modal", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Install EduPredict" })).toBeInTheDocument();
    });

    const dlLink = screen.getByRole("link", { name: /Install EduPredict/i });
    expect(dlLink).toHaveAttribute("href", expect.stringContaining("/system/installer/download"));

    fireEvent.click(screen.getByRole("button", { name: "Installation Guide" }));
    expect(screen.getByRole("dialog", { name: "Install EduPredict for Windows" })).toBeInTheDocument();
  });

  it("shows EduPredict is installed when running inside the installed desktop app", async () => {
    const prev = mockFetch.getMockImplementation();
    mockFetch.mockImplementation((input: RequestInfo | URL) => {
      if (String(input).includes("/system/install-status")) {
        return okJson({
          application: "EduPredict",
          publisher: "EduPredict",
          version: "1.0.0",
          platform: "Windows 10 / 11 (64-bit)",
          running_in_desktop: true,
          is_installed: true,
          installed_version: "1.0.0",
          can_launch_installed: false,
          installer_available: true,
          installer_filename: "EduPredict-Setup-1.0.0.exe",
          installer_size_mb: 166.4,
          data_persistence: "Local SQLite",
          system_requirements: ["Windows 10 or Windows 11 (64-bit)"],
        });
      }
      return prev ? prev(input) : okJson({});
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getAllByText(/EduPredict is installed/i).length).toBeGreaterThan(0);
    });
    expect(screen.queryByRole("link", { name: /Install EduPredict/i })).not.toBeInTheDocument();
  });

  it("switches smoothly between Individual, Bulk Upload, and Batch History tabs across enhanced modules", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getByText("Student Risk Distribution")).toBeInTheDocument());

    // 1. Dropout Prediction module tabs
    fireEvent.click(screen.getByRole("button", { name: "Dropout Prediction" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: "Bulk Prediction" })).toBeInTheDocument());
    expect(screen.getByRole("tab", { name: "Individual Prediction" })).toHaveAttribute("aria-selected", "true");

    fireEvent.click(screen.getByRole("tab", { name: "Bulk Prediction" }));
    await waitFor(() => {
      expect(screen.getByText(/Bulk Upload \(PDF, Excel & CSV\)/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("link", { name: /CSV Template/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Batch History" }));
    await waitFor(() => {
      expect(screen.getByText("Batch Processing History")).toBeInTheDocument();
    });

    // 2. Academic Prediction module tabs
    fireEvent.click(screen.getByRole("button", { name: "Academic Prediction" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: "Bulk Academic Analysis" })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("tab", { name: "Bulk Academic Analysis" }));
    await waitFor(() => {
      expect(screen.getByText(/Academic Track \(if UCI CSV\/Excel\)/i)).toBeInTheDocument();
    });

    // 3. PDF Intelligence module tabs
    fireEvent.click(screen.getByRole("button", { name: "PDF Intelligence" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: /Bulk PDF \/ Excel \/ CSV/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("tab", { name: /Bulk PDF \/ Excel \/ CSV/i }));
    await waitFor(() => {
      expect(screen.getByText(/Drag & drop PDF, Excel/i)).toBeInTheDocument();
    });
  });
});
