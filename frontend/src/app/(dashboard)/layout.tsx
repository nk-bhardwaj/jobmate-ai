import { Suspense } from "react";
import DashboardLayoutClient from "./dashboard-layout-client";

export const instant = false;

export default function DashboardLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <Suspense fallback={<div className="p-8">Loading workspace…</div>}>
      <DashboardLayoutClient>{children}</DashboardLayoutClient>
    </Suspense>
  );
}
