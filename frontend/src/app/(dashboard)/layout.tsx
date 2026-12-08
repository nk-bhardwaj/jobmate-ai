"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { useAuth } from "../../lib/auth/context";
import { NAV_ITEMS, SidebarContent } from "../../components/dashboard/sidebar";
import { Topbar } from "../../components/dashboard/topbar";

export default function DashboardLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const { user, logout, isLoading, isAuthenticated } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Route guard for the whole group. The token is in sessionStorage, which
  // middleware cannot read, so protection has to happen here on the client.
  useEffect(() => {
    if (!isLoading && !isAuthenticated) router.replace("/login");
  }, [isLoading, isAuthenticated, router]);

  const segments = pathname.split("/").filter(Boolean);
  const breadcrumbs = [
    { label: "Workspace", href: segments.length > 1 ? "/overview" : undefined },
    ...segments.map((segment, index) => {
      const href = "/" + segments.slice(0, index + 1).join("/");
      return {
        label: NAV_ITEMS.find((item) => item.href === href)?.label ?? segment,
        href: index === segments.length - 1 ? undefined : href,
      };
    }),
  ];

  async function handleLogout() {
    await logout();
    router.push("/login");
  }

  if (isLoading || !isAuthenticated) {
    return (
      <div className="flex flex-1 items-center justify-center p-8 text-sm text-muted">
        {isLoading ? "Loading…" : "Redirecting to sign in…"}
      </div>
    );
  }

  return (
    <div className="flex flex-1">
      {/* Desktop sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-border bg-surface md:sticky md:top-0 md:block md:h-screen">
        <SidebarContent pathname={pathname} />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          breadcrumbs={breadcrumbs}
          userName={user?.name}
          onOpenNav={() => setDrawerOpen(true)}
          onLogout={handleLogout}
        />

        <main className="flex-1 p-4 md:p-8">{children}</main>
      </div>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div
            className="absolute inset-0 bg-foreground/40"
            onClick={() => setDrawerOpen(false)}
            aria-hidden="true"
          />
          <div className="absolute inset-y-0 left-0 w-64 border-r border-border bg-surface shadow-lg">
            <div className="flex justify-end p-2">
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation"
                className="p-1 text-muted hover:text-foreground"
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>
            <SidebarContent pathname={pathname} onNavigate={() => setDrawerOpen(false)} />
          </div>
        </div>
      )}
    </div>
  );
}
