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
import { BrandMark } from "../ui/brand-mark";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  group: "Workspace" | "Dossiers" | "System";
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard, group: "Workspace" },
  { href: "/discovery", label: "Job Discovery", icon: Radar, group: "Workspace" },
  { href: "/recommended-jobs", label: "Recommended Jobs", icon: Sparkles, group: "Workspace" },
  { href: "/resumes", label: "My Resumes", icon: FileText, group: "Dossiers" },
  { href: "/saved-jobs", label: "Saved Jobs", icon: Bookmark, group: "Dossiers" },
  { href: "/activity", label: "Activity", icon: Activity, group: "System" },
  { href: "/settings", label: "Settings", icon: Settings, group: "System" },
];

const GROUPS: NavItem["group"][] = ["Workspace", "Dossiers", "System"];

export function SidebarContent({
  pathname,
  onNavigate,
}: {
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <div className="flex h-full flex-col bg-white">
      {/* Brand header */}
      <div className="flex h-16 items-center justify-between border-b border-slate-200/80 px-5">
        <Link
          href="/overview"
          onClick={onNavigate}
          className="flex items-center gap-2.5 text-slate-950 transition-opacity duration-150 hover:opacity-85"
        >
          <BrandMark className="h-7 w-7 shrink-0" />
          <span className="text-[17px] font-semibold tracking-tight">{siteConfig.name}</span>
        </Link>
        <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[10px] font-medium text-slate-500">
          v{siteConfig.version}
        </span>
      </div>

      {/* Grouped navigation */}
      <nav aria-label="Primary navigation" className="flex flex-1 flex-col gap-6 overflow-y-auto px-3.5 py-5">
        {GROUPS.map((group) => {
          const items = NAV_ITEMS.filter((item) => item.group === group);
          return (
            <div key={group}>
              <p className="px-3 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                {group}
              </p>
              <ul className="mt-2 flex flex-col gap-1">
                {items.map(({ href, label, icon: Icon }) => {
                  const active = pathname === href || pathname.startsWith(`${href}/`);
                  return (
                    <li key={href}>
                      <Link
                        href={href}
                        onClick={onNavigate}
                        aria-current={active ? "page" : undefined}
                        className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13.5px] transition-all duration-150 ${
                          active
                            ? "bg-teal-50/90 font-semibold text-teal-900"
                            : "font-medium text-slate-600 hover:bg-slate-100/75 hover:text-slate-950"
                        }`}
                      >
                        <Icon
                          size={16}
                          className={`shrink-0 transition-colors duration-150 ${
                            active
                              ? "text-teal-700"
                              : "text-slate-400 group-hover:text-slate-700"
                          }`}
                          aria-hidden="true"
                        />
                        <span className="truncate">{label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>

      {/* Bottom status widget */}
      <div className="p-3.5">
        <div className="rounded-xl border border-slate-200/80 bg-slate-50/90 p-3.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
              Discovery Engine
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-700">
              <span className="h-1.5 w-1.5 rounded-full bg-teal-600" aria-hidden="true" />
              Active
            </span>
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
            Continuously indexing verified roles against your dossier.
          </p>
        </div>
      </div>
    </div>
  );
}
