import type { ReactNode } from "react";
import AppSidebar from "../components/layout/AppSidebar";
import Topbar from "../components/layout/Topbar";

export default function MainLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <AppSidebar />

      <div className="min-w-0 flex-1">
        <Topbar />
        <main className="p-6">{children}</main>
      </div>
    </div>
  );
}
