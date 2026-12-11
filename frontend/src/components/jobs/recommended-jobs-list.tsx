import Link from "next/link";
import { ExternalLink } from "lucide-react";
import type { RecommendedJob } from "./types";
import { CompanyLogo } from "./company-logo";
import { ApplicationStatusBadge } from "../applications/status-badge";
import type { ApplicationStatus } from "../applications/types";

export function RecommendedJobsList({
  jobs,
  total,
  savingJobId = null,
  applicationStatuses,
  onSave,
}: {
  jobs: RecommendedJob[];
  total: number;
  savingJobId?: string | null;
  applicationStatuses?: Map<string, ApplicationStatus>;
  onSave: (job: RecommendedJob) => void;
}) {
  if (jobs.length === 0) {
    return (
      <section className="flex flex-col gap-1 border-y border-slate-100 py-6">
        <h2 className="text-lg leading-tight font-semibold tracking-tight text-black">
          No matches yet
        </h2>
        <p className="text-sm text-slate-800">
          Run discovery once your resume has been parsed. New roles will be scored against your
          profile and appear here.
        </p>
      </section>
    );
  }

  return (
    <section aria-labelledby="jobs-heading" className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-4">
        <div className="flex items-baseline gap-2">
          <h2 id="jobs-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
            Recommended jobs
          </h2>
          <span className="font-mono text-xs text-slate-500">{total}</span>
        </div>
        <p className="text-xs text-slate-500">
          Showing {jobs.length} of {total}
        </p>
      </div>

      <ul className="divide-y divide-slate-100 border-y border-slate-100">
        {jobs.map((job) => {
          const status = applicationStatuses?.get(job.id);
          return (
            <li key={job.id}>
              <div className="flex items-center gap-2 py-3.5">
                <Link
                  href={`/jobs/${job.id}`}
                  className="flex min-w-0 flex-1 items-center gap-3 text-left transition-colors hover:opacity-90"
                >
                  <CompanyLogo
                    company={job.company}
                    fallback={job.title}
                    applicationUrl={job.application_url}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-black">{job.title}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-800">
                      {job.company && <span className="truncate">{job.company}</span>}
                      {job.location && <span className="truncate">{job.location}</span>}
                      {!job.company && !job.location && <span>—</span>}
                    </div>
                  </div>

                  <span className="hidden w-10 shrink-0 text-right font-mono text-sm font-semibold text-black sm:inline">
                    {Math.max(0, Math.min(100, Math.round(job.match.relevance_score)))}%
                  </span>
                </Link>

                {status && <ApplicationStatusBadge status={status} />}

                <button
                  type="button"
                  onClick={() => onSave(job)}
                  disabled={savingJobId === job.id}
                  className="inline-flex min-h-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-black transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {savingJobId === job.id ? "Saving…" : "Save"}
                </button>

                <a
                  href={job.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-xl bg-teal-700 px-3 py-2 text-xs font-semibold text-white transition-colors duration-150 hover:bg-teal-800"
                >
                  Apply
                  <ExternalLink size={13} aria-hidden="true" />
                </a>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
