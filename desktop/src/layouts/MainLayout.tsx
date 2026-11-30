import { useState, type ReactNode } from "react";
import type { PageId } from "../types/navigation";
import AppSidebar from "../components/layout/AppSidebar";
import Topbar from "../components/layout/Topbar";

type Props = {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  unreadNotifications?: number;
  children: ReactNode;
};

export default function MainLayout({
  activePage,
  onNavigate,
  unreadNotifications = 0,
  children,
}: Props) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[var(--background)] text-[var(--text-primary)]">
      <AppSidebar
        activePage={activePage}
        onNavigate={onNavigate}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          activePage={activePage}
          onNavigate={onNavigate}
          onOpenMobileMenu={() => setMobileOpen(true)}
          unreadNotifications={unreadNotifications}
        />
        <main className="mx-auto w-full max-w-[1440px] flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
