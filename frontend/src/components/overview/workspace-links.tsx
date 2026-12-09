import Link from "next/link";
import { ArrowRight } from "lucide-react";

const LINKS = [
  {
    href: "/jobs",
    label: "Jobs",
    description: "Run discovery and review roles matched to your resume",
  },
  {
    href: "/resumes",
    label: "My Resumes",
    description: "Manage the resumes behind your dossier",
  },
  {
    href: "/saved-jobs",
    label: "Saved Jobs",
    description: "Roles you have set aside to review later",
  },
  {
    href: "/activity",
    label: "Activity",
    description: "A chronological log of workspace events",
  },
  {
    href: "/settings",
    label: "Settings",
    description: "Account and workspace preferences",
  },
];

export function WorkspaceLinks() {
  return (
    <section aria-labelledby="workspace-links-heading" className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between">
        <h2
          id="workspace-links-heading"
          className="text-lg leading-tight font-semibold tracking-tight text-black"
        >
          Your workspace
        </h2>
        <span className="text-xs text-slate-400">{LINKS.length} tools</span>
      </div>

      <ul className="divide-y divide-slate-100 border-y border-slate-100">
        {LINKS.map((item, index) => (
          <li key={item.href}>
            <Link
              href={item.href}
              className="group flex items-baseline gap-5 py-3.5 transition-colors duration-150"
            >
              <span className="shrink-0 font-mono text-xs text-slate-400">
                {String(index + 1).padStart(2, "0")}
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-2 text-sm font-semibold text-black transition-colors duration-150 group-hover:text-teal-800">
                  {item.label}
                  <ArrowRight
                    size={13}
                    className="text-slate-300 transition-colors duration-150 group-hover:text-teal-700"
                    aria-hidden="true"
                  />
                </span>
                <span className="mt-0.5 block text-xs leading-relaxed text-slate-600">
                  {item.description}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
