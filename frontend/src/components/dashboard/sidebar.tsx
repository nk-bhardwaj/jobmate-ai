"use client";

import Link from "next/link";
import {
  Activity,
  Bookmark,
  FileText,
  LayoutDashboard,
  Radar,
  Settings,
  Sparkles,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { siteConfig } from "../../config/site";

export const NAV_ITEMS: { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard },
  { href: "/discovery", label: "Job Discovery", icon: Radar },
  { href: "/recommended-jobs", label: "Recommended Jobs", icon: Sparkles },
  { href: "/resumes", label: "My Resumes", icon: FileText },
  { href: "/saved-jobs", label: "Saved Jobs", icon: Bookmark },
  { href: "/activity", label: "Activity", icon: Activity },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function SidebarContent({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-border px-5 py-5">
        <p className="font-editorial text-xl text-foreground">
          {siteConfig.name} <span className="font-mono text-xs text-muted">v{siteConfig.version}</span>
        </p>
      </div>
      <nav className="flex flex-1 flex-col gap-1 overflow-y-auto p-3">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 border px-3 py-2 text-sm transition-colors ${
                active
                  ? "border-border bg-background font-medium text-foreground"
                  : "border-transparent text-muted hover:bg-surface-hover hover:text-foreground"
              }`}
            >
              <Icon size={16} aria-hidden="true" />
              {label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
