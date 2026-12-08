import Link from "next/link";
import { ArrowRight, Eye, FileText, Loader2 } from "lucide-react";

export interface ResumeSummary {
  id: string;
  file_name: string;
  file_type: string;
  parse_status: string;
  created_at: string;
}

const STATUS_STYLES: Record<string, string> = {
  COMPLETED: "bg-primary-container text-on-primary-container",
  FAILED: "bg-error-container text-on-error-container",
};

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider ${
        STATUS_STYLES[status] ?? "bg-background-secondary text-muted"
      }`}
    >
      {status}
    </span>
  );
}

export function ResumeSection({
  resumes,
  error,
  openingId,
  viewError,
  onView,
}: {
  resumes: ResumeSummary[] | null;
  error: boolean;
  openingId: string | null;
  viewError: string | null;
  onView: (resume: ResumeSummary) => void;
}) {
  if (error) {
    return (
      <section className="border border-border bg-surface p-6">
        <p className="text-muted">Couldn't load your resumes. Refresh the page to try again.</p>
      </section>
    );
  }

  if (resumes === null) {
    return (
      <section aria-busy="true" className="flex flex-col gap-3">
        <div className="h-4 w-28 animate-pulse bg-surface-hover" />
        <div className="h-16 animate-pulse border border-border bg-surface" />
        <div className="h-16 animate-pulse border border-border bg-surface" />
      </section>
    );
  }

  if (resumes.length === 0) {
    return (
      <section className="border border-border bg-surface p-8 md:p-10">
        <span className="flex h-11 w-11 items-center justify-center bg-primary-container text-on-primary-container">
          <FileText size={20} aria-hidden="true" />
        </span>
        <h2 className="section-heading mt-5">Add your first resume</h2>
        <p className="mt-2 max-w-xl text-muted">
          Uploading a resume kicks off parsing into a structured dossier and launches automatic job
          discovery. Once it's processed, Northline keeps evaluating new openings against your
          profile on every run.
        </p>
        <Link
          href="/resumes"
          className="mt-6 inline-flex items-center gap-2 bg-primary px-4 py-2.5 text-sm font-medium text-on-primary transition-colors hover:bg-secondary"
        >
          Upload a resume
          <ArrowRight size={15} aria-hidden="true" />
        </Link>
      </section>
    );
  }

  return (
    <section>
      <div className="flex items-baseline justify-between">
        <h2 className="section-heading">Resumes</h2>
        <Link href="/resumes" className="text-sm font-medium text-primary hover:underline">
          Manage
        </Link>
      </div>
      <ul className="mt-4 divide-y divide-border border-y border-border">
        {resumes.map((resume) => (
          <li
            key={resume.id}
            className="flex items-center justify-between gap-4 py-4 transition-colors hover:bg-surface/70"
          >
            <div className="flex min-w-0 items-center gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center bg-background-secondary text-muted">
                <FileText size={16} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate font-medium text-foreground">{resume.file_name}</p>
                <p className="mt-1 flex items-center gap-2 text-xs text-muted">
                  <StatusBadge status={resume.parse_status} />
                  {formatDate(resume.created_at)}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onView(resume)}
              disabled={openingId === resume.id}
              className="inline-flex shrink-0 items-center gap-1.5 border border-border px-3 py-1.5 text-sm text-foreground transition-colors hover:bg-surface-hover disabled:opacity-60"
            >
              {openingId === resume.id ? (
                <Loader2 size={14} className="animate-spin" aria-hidden="true" />
              ) : (
                <Eye size={14} aria-hidden="true" />
              )}
              {openingId === resume.id ? "Opening…" : "View"}
            </button>
          </li>
        ))}
      </ul>
      {viewError && <p className="mt-2 text-sm text-error">{viewError}</p>}
    </section>
  );
}
