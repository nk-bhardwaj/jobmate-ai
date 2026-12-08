import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Bookmark,
  FileText,
  Radar,
  Settings,
  Sparkles,
} from "lucide-react";

const LINKS = [
  {
    href: "/discovery",
    label: "Job Discovery",
    description: "Recent discovery runs across verified sources",
    icon: Radar,
    iconBg: "bg-teal-50 text-teal-700",
  },
  {
    href: "/recommended-jobs",
    label: "Recommended Jobs",
    description: "Highest-relevance matches, ranked by evidence",
    icon: Sparkles,
    iconBg: "bg-indigo-50 text-indigo-700",
  },
  {
    href: "/resumes",
    label: "My Resumes",
    description: "Manage the resumes behind your dossier",
    icon: FileText,
    iconBg: "bg-sky-50 text-sky-700",
  },
  {
    href: "/saved-jobs",
    label: "Saved Jobs",
    description: "Roles you have set aside to review later",
    icon: Bookmark,
    iconBg: "bg-amber-50 text-amber-700",
  },
  {
    href: "/activity",
    label: "Activity",
    description: "A chronological log of workspace events",
    icon: Activity,
    iconBg: "bg-emerald-50 text-emerald-700",
  },
  {
    href: "/settings",
    label: "Settings",
    description: "Account and workspace preferences",
    icon: Settings,
    iconBg: "bg-slate-100 text-slate-700",
  },
];

export function WorkspaceLinks() {
  return (
    <section aria-labelledby="workspace-links-heading" className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2
          id="workspace-links-heading"
          className="text-base font-semibold tracking-tight text-slate-900"
        >
          Workspace modules
        </h2>
        <span className="text-xs font-medium text-slate-500">{LINKS.length} tools</span>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className="card-elevated group flex items-start justify-between gap-4 p-5 transition-all duration-150 hover:-translate-y-0.5 hover:border-slate-300/90 hover:shadow-md"
            >
              <div className="flex min-w-0 items-start gap-3.5">
                <span
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${item.iconBg}`}
                >
                  <Icon size={17} aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-slate-900 transition-colors duration-150 group-hover:text-teal-800">
                    {item.label}
                  </span>
                  <span className="mt-1 block text-xs leading-relaxed text-slate-500">
                    {item.description}
                  </span>
                </span>
              </div>
              <ArrowRight
                size={15}
                className="mt-1 shrink-0 text-slate-400 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-teal-700"
                aria-hidden="true"
              />
            </Link>
          );
        })}
      </div>
    </section>
  );
}
