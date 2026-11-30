import { useCallback, useEffect, useState } from "react";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import MainLayout from "./layouts/MainLayout";
import About from "./pages/About";
import AcademicPrediction from "./pages/AcademicPrediction";
import AiInsights from "./pages/AiInsights";
import Dashboard from "./pages/Dashboard";
import Datasets from "./pages/Datasets";
import DropoutPrediction from "./pages/DropoutPrediction";
import ModelPerformance from "./pages/ModelPerformance";
import Notifications from "./pages/Notifications";
import PdfIntelligence from "./pages/PdfIntelligence";
import PredictionHistory from "./pages/PredictionHistory";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import StudentAnalytics from "./pages/StudentAnalytics";
import Students from "./pages/Students";
import { getNotifications } from "./services/api";
import type { PageId } from "./types/navigation";

export default function App() {
  const [activePage, setActivePage] = useState<PageId>("dashboard");
  const [selectedStudentId, setSelectedStudentId] = useState<number | null>(null);
  const [unreadCount, setUnreadCount] = useState(0);

  const refreshUnread = useCallback(async () => {
    try {
      const res = await getNotifications(true);
      setUnreadCount(res.unread_count);
    } catch {
      // Ignore offline polling errors
    }
  }, []);

  useEffect(() => {
    void refreshUnread();
    const timer = window.setInterval(() => void refreshUnread(), 20000);
    return () => window.clearInterval(timer);
  }, [refreshUnread]);

  const navigate = (page: PageId, studentId?: number) => {
    if (studentId !== undefined) {
      setSelectedStudentId(studentId);
    }
    setActivePage(page);
    void refreshUnread();
  };

  const renderPage = () => {
    switch (activePage) {
      case "dashboard":
        return <Dashboard onNavigate={navigate} />;
      case "students":
        return <Students onNavigate={navigate} />;
      case "pdf-intelligence":
        return <PdfIntelligence onNavigate={navigate} />;
      case "datasets":
        return <Datasets />;
      case "analytics":
        return <StudentAnalytics initialStudentId={selectedStudentId} />;
      case "dropout-prediction":
        return (
          <DropoutPrediction
            initialStudentId={selectedStudentId}
            onNavigate={navigate}
          />
        );
      case "academic-prediction":
        return <AcademicPrediction />;
      case "ai-insights":
        return <AiInsights initialStudentId={selectedStudentId} />;
      case "prediction-history":
        return <PredictionHistory />;
      case "reports":
        return <Reports />;
      case "model-performance":
        return <ModelPerformance />;
      case "notifications":
        return <Notifications onUnreadChange={setUnreadCount} />;
      case "settings":
        return <Settings />;
      case "about":
        return <About />;
    }
  };

  return (
    <ThemeProvider>
      <ToastProvider>
        <MainLayout
          activePage={activePage}
          onNavigate={(page) => navigate(page)}
          unreadNotifications={unreadCount}
        >
          {renderPage()}
        </MainLayout>
      </ToastProvider>
    </ThemeProvider>
  );
}
