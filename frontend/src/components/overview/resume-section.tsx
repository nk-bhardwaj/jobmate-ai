import Link from "next/link";
import { AlertCircle, ArrowRight, CheckCircle2, Eye, Loader2 } from "lucide-react";
import {
  FileTypeBadge,
  StatusBadge,
  formatDate,
  type ResumeSummary,
} from "../resumes/resume-meta";

export type { ResumeSummary };

const EXTRACTION_SIGNALS = [
  "Core technical skills & domain competencies",
  "Role progression, seniority & verified tenure",
  "Continuous scoring against newly discovered jobs",
];

export function ResumeSection({
  resumes,
  error,
  openingId,
  viewError,
  onView,
  onUploadClick,
  uploading,
  showEmptyState = true,
  showManageLink = true,
}: {
  resumes: ResumeSummary[] | null;
  error: boolean;
  openingId: string | null;
  viewError: string | null;
  onView: (resume: ResumeSummary) => void;
  onUploadClick?: () => void;
  uploading?: boolean;
  showEmptyState?: boolean;
  showManageLink?: boolean;
}) {
  if (error) {
    return (
      <section className="flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-5 text-red-900">
        <AlertCircle size={18} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold">Unable to load resumes</p>
          <p className="mt-0.5 text-xs text-red-700">
            Couldn&apos;t retrieve your dossier files. Refresh the page to try again.
          </p>
        </div>
      </section>
    );
  }

  if (resumes === null) {
    return (
      <section aria-busy="true" className="card-elevated overflow-hidden p-6">
        <div className="flex items-center justify-between">
          <div className="h-5 w-28 animate-pulse rounded-lg bg-slate-100" />
          <div className="h-4 w-14 animate-pulse rounded-lg bg-slate-100" />
        </div>
        <div className="mt-5 flex flex-col gap-3">
          <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
          <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
        </div>
      </section>
    );
  }

  if (resumes.length === 0) {
    if (!showEmptyState) return null;
    return (
      <section className="flex flex-col gap-6 border-y border-slate-100 py-6 md:flex-row md:items-start md:justify-between">
        <div className="max-w-xl">
          <h2 className="text-lg leading-tight font-semibold tracking-tight text-black">
            Upload your first resume
          </h2>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
            Parsing turns your resume into a structured dossier and starts job discovery. Once
            processed, Northline keeps evaluating new openings against your profile.
          </p>
          {onUploadClick ? (
            <button
              type="button"
              onClick={onUploadClick}
              disabled={uploading}
              className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {uploading ? (
                <Loader2 size={15} className="animate-spin" aria-hidden="true" />
              ) : (
                <ArrowRight size={15} aria-hidden="true" />
              )}
              {uploading ? "Uploading…" : "Upload a resume"}
            </button>
          ) : (
            <Link
              href="/resumes"
              className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-teal-800"
            >
              Upload a resume
              <ArrowRight size={15} aria-hidden="true" />
            </Link>
          )}
        </div>

        <div className="md:max-w-xs">
          <p className="text-xs font-medium text-slate-400">What Northline extracts</p>
          <ul className="mt-3 flex flex-col gap-2">
            {EXTRACTION_SIGNALS.map((signal) => (
              <li key={signal} className="flex items-start gap-2 text-[13px] text-slate-700">
                <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-teal-600" aria-hidden="true" />
                <span>{signal}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="resumes-heading" className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-4">
        <div className="flex items-baseline gap-2">
          <h2 id="resumes-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
            Resumes
          </h2>
          <span className="font-mono text-xs text-slate-400">{resumes.length}</span>
        </div>
        {showManageLink && (
          <Link
            href="/resumes"
            className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 transition-colors duration-150 hover:text-teal-900"
          >
            Manage
            <ArrowRight size={13} aria-hidden="true" />
          </Link>
        )}
      </div>

      <ul className="divide-y divide-slate-100 border-y border-slate-100">
        {resumes.map((resume) => {
          const isOpening = openingId === resume.id;
          return (
            <li
              key={resume.id}
              className="flex items-center justify-between gap-4 py-3.5 transition-colors duration-150 hover:bg-slate-50/60"
            >
              <div className="flex min-w-0 items-center gap-3.5">
                <FileTypeBadge fileName={resume.file_name} fileType={resume.file_type} />
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-black">
                    {resume.file_name}
                  </p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                    <StatusBadge status={resume.parse_status} />
                    <span className="font-mono text-[11px]">{formatDate(resume.created_at)}</span>
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onView(resume)}
                disabled={isOpening}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white min-h-11 px-4 py-2.5 text-xs font-semibold text-slate-800 transition-all duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-black disabled:opacity-60"
              >
                {isOpening ? (
                  <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                ) : (
                  <Eye size={13} aria-hidden="true" />
                )}
                {isOpening ? "Opening…" : "View"}
              </button>
            </li>
          );
        })}
      </ul>

      {viewError && (
        <p
          role="alert"
          className="flex items-center gap-1.5 border-t border-red-100 bg-red-50/70 px-6 py-2.5 text-xs text-red-700"
        >
          <AlertCircle size={13} aria-hidden="true" />
          {viewError}
        </p>
      )}
    </section>
  );
}
