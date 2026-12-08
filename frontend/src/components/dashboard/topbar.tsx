"use client";

import Link from "next/link";
import { LogOut, Menu } from "lucide-react";

export interface Crumb {
  label: string;
  href?: string;
}

function getInitials(name: string | undefined): string {
  if (!name) return "–";
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function Topbar({
  breadcrumbs,
  userName,
  onOpenNav,
  onLogout,
}: {
  breadcrumbs: Crumb[];
  userName?: string;
  onOpenNav: () => void;
  onLogout: () => void;
}) {
  return (
    <header className="sticky top-0 z-30 flex items-center justify-between border-b border-border bg-background px-4 py-3 md:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenNav}
          aria-label="Open navigation"
          className="p-1 text-muted hover:text-foreground md:hidden"
        >
          <Menu size={20} aria-hidden="true" />
        </button>
        <nav aria-label="Breadcrumb">
          <ol className="flex items-center gap-2 text-sm">
            {breadcrumbs.map((crumb, index) => (
              <li key={`${crumb.label}-${index}`} className="flex items-center gap-2">
                {index > 0 && (
                  <span aria-hidden="true" className="text-muted">
                    /
                  </span>
                )}
                {crumb.href ? (
                  <Link href={crumb.href} className="text-muted transition-colors hover:text-foreground">
                    {crumb.label}
                  </Link>
                ) : (
                  <span aria-current="page" className="font-medium text-foreground">
                    {crumb.label}
                  </span>
                )}
              </li>
            ))}
          </ol>
        </nav>
      </div>

      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className="flex h-8 w-8 items-center justify-center bg-primary font-mono text-xs text-on-primary"
        >
          {getInitials(userName)}
        </span>
        <span className="hidden text-sm text-foreground sm:inline">{userName ?? "…"}</span>
        <button
          type="button"
          onClick={onLogout}
          className="flex items-center gap-2 border border-border px-3 py-1.5 text-sm text-muted transition-colors hover:bg-surface-hover hover:text-foreground"
        >
          <LogOut size={14} aria-hidden="true" />
          <span className="hidden sm:inline">Sign out</span>
        </button>
      </div>
    </header>
  );
}
