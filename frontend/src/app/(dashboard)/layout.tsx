import DashboardLayoutClient from "./dashboard-layout-client";

export const instant = false;

export default function DashboardLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return <DashboardLayoutClient>{children}</DashboardLayoutClient>;
}
