import Link from "next/link";
import { AlertCircle, ArrowRight, CheckCircle2, Eye, FileText, Loader2 } from "lucide-react";

export interface ResumeSummary {
  id: string;
  file_name: string;
  file_type: string;
  parse_status: string;
  created_at: string;
}

const STATUS_META: Record<string, { badgeClass: string; dotClass: string }> = {
  COMPLETED: {
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200/80",
    dotClass: "bg-emerald-500",
  },
  FAILED: {
    badgeClass: "bg-red-50 text-red-800 border-red-200/80",
    dotClass: "bg-red-500",
  },
  PROCESSING: {
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200/80",
    dotClass: "bg-amber-500",
  },
};

const EXTRACTION_SIGNALS = [
  "Core technical skills & domain competencies",
  "Role progression, seniority & verified tenure",
  "Continuous scoring against newly discovered jobs",
];

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function getFileExtensionLabel(fileName: string, fileType: string): {
  label: string;
  badgeClass: string;
} {
  if (fileType === "application/pdf" || fileName.toLowerCase().endsWith(".pdf")) {
    return { label: "PDF", badgeClass: "bg-rose-50 text-rose-700 border-rose-200/80" };
  }
  if (fileName.toLowerCase().endsWith(".docx")) {
    return { label: "DOCX", badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-200/80" };
  }
  if (fileName.toLowerCase().endsWith(".doc")) {
    return { label: "DOC", badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-200/80" };
  }
  return { label: "DOC", badgeClass: "bg-slate-100 text-slate-700 border-slate-200" };
}

function StatusBadge({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? {
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
    dotClass: "bg-slate-400",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold tracking-wide uppercase ${meta.badgeClass}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${meta.dotClass}`} aria-hidden="true" />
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
  showEmptyState = true,
  showManageLink = true,
}: {
  resumes: ResumeSummary[] | null;
  error: boolean;
  openingId: string | null;
  viewError: string | null;
  onView: (resume: ResumeSummary) => void;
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
      <section className="card-elevated overflow-hidden">
        <div className="grid gap-8 p-7 md:grid-cols-12 md:p-8">
          <div className="md:col-span-7">
            <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
              <FileText size={22} aria-hidden="true" />
            </div>
            <h2 className="mt-5 text-xl font-semibold tracking-tight text-slate-950">
              Upload your first resume
            </h2>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-slate-500">
              Uploading a resume kicks off parsing into a structured dossier and launches automatic
              job discovery. Once it&apos;s processed, Northline continuously evaluates new
              openings against your profile.
            </p>
            <Link
              href="/resumes"
              className="mt-6 inline-flex items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all duration-150 hover:bg-teal-800"
            >
              Upload a resume
              <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>

          <div className="flex flex-col justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-5 md:col-span-5">
            <p className="text-xs font-semibold tracking-wider text-slate-400 uppercase">
              What Northline extracts
            </p>
            <ul className="mt-4 flex flex-col gap-3">
              {EXTRACTION_SIGNALS.map((signal) => (
                <li key={signal} className="flex items-start gap-2.5 text-[13px] text-slate-700">
                  <CheckCircle2
                    size={16}
                    className="mt-0.5 shrink-0 text-teal-600"
                    aria-hidden="true"
                  />
                  <span>{signal}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section aria-labelledby="resumes-heading" className="card-elevated overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-slate-100 px-6 py-4">
        <div className="flex items-center gap-2.5">
          <h2 id="resumes-heading" className="text-base font-semibold tracking-tight text-slate-900">
            Resumes
          </h2>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-600">
            {resumes.length}
          </span>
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

      <ul className="divide-y divide-slate-100">
        {resumes.map((resume) => {
          const ext = getFileExtensionLabel(resume.file_name, resume.file_type);
          const isOpening = openingId === resume.id;
          return (
            <li
              key={resume.id}
              className="flex items-center justify-between gap-4 px-6 py-4 transition-colors duration-150 hover:bg-slate-50/80"
            >
              <div className="flex min-w-0 items-center gap-3.5">
                <div
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border font-mono text-[10px] font-semibold ${ext.badgeClass}`}
                >
                  {ext.label}
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-900">
                    {resume.file_name}
                  </p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <StatusBadge status={resume.parse_status} />
                    <span className="font-mono text-[11px]">{formatDate(resume.created_at)}</span>
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onView(resume)}
                disabled={isOpening}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-2xs transition-all duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-950 disabled:opacity-60"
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
