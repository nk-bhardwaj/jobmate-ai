"use client";

import Link from "next/link";
import { Building2, ExternalLink, MapPin } from "lucide-react";
import type { RecommendedJob } from "./types";
import { CompanyLogo } from "./company-logo";

function scoreTier(score: number): { label: string; textClass: string } {
  if (score >= 80) return { label: "Strong fit", textClass: "text-teal-700" };
  if (score >= 60) return { label: "Good fit", textClass: "text-slate-700" };
  return { label: "Fair fit", textClass: "text-slate-600" };
}

export function RecommendedJobsList({
  jobs,
  total,
}: {
  jobs: RecommendedJob[];
  total: number;
}) {
  if (jobs.length === 0) {
    return (
      <section className="flex flex-col gap-1 border-y border-slate-100 py-6">
        <h2 className="text-lg leading-tight font-semibold tracking-tight text-black">
          No matches yet
        </h2>
        <p className="text-sm text-slate-600">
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
          <span className="font-mono text-xs text-slate-400">{total}</span>
        </div>
        <p className="text-xs text-slate-400">
          Showing {jobs.length} of {total}
        </p>
      </div>

      <ul className="divide-y divide-slate-100 border-y border-slate-100">
        {jobs.map((job) => {
          const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
          const tier = scoreTier(score);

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
                    <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
                      {job.company && (
                        <span className="inline-flex items-center gap-1 truncate">
                          <Building2 size={12} className="text-slate-400" aria-hidden="true" />
                          {job.company}
                        </span>
                      )}
                      {job.location && (
                        <span className="inline-flex items-center gap-1 truncate">
                          <MapPin size={12} className="text-slate-400" aria-hidden="true" />
                          {job.location}
                        </span>
                      )}
                      {!job.company && !job.location && <span>—</span>}
                    </div>
                  </div>

                  <span className={`hidden shrink-0 text-xs font-medium sm:inline ${tier.textClass}`}>
                    {tier.label}
                  </span>
                  <span className="w-10 shrink-0 text-right font-mono text-sm font-semibold text-black">
                    {score}%
                  </span>
                </Link>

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
