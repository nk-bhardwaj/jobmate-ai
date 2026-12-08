import Link from "next/link";
import { ArrowRight } from "lucide-react";

const LINKS = [
  { href: "/discovery", label: "Job Discovery", description: "Recent discovery runs across verified sources" },
  { href: "/recommended-jobs", label: "Recommended Jobs", description: "Highest-relevance matches, ranked by evidence" },
  { href: "/resumes", label: "My Resumes", description: "Manage the resumes behind your dossier" },
  { href: "/saved-jobs", label: "Saved Jobs", description: "Jobs you've set aside to review later" },
  { href: "/activity", label: "Activity", description: "A chronological log of workspace events" },
  { href: "/settings", label: "Settings", description: "Account and workspace preferences" },
];

export function WorkspaceLinks() {
  return (
    <section>
      <p className="eyebrow text-muted">Around the workspace</p>
      <div className="mt-4 grid gap-x-10 sm:grid-cols-2">
        {LINKS.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="group flex items-center justify-between gap-3 border-t border-border py-4"
          >
            <span>
              <span className="text-sm font-medium text-foreground group-hover:text-primary">
                {item.label}
              </span>
              <span className="block text-xs text-muted">{item.description}</span>
            </span>
            <ArrowRight
              size={14}
              className="shrink-0 text-muted transition-transform group-hover:translate-x-0.5"
              aria-hidden="true"
            />
          </Link>
        ))}
      </div>
    </section>
  );
}
