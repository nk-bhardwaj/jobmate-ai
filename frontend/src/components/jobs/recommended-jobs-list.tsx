"use client";

import Link from "next/link";
import {
  Building2,
  ExternalLink,
  MapPin,
  Sparkles,
} from "lucide-react";
import type { RecommendedJob } from "./types";

function scoreTier(score: number): { label: string; badgeClass: string } {
  if (score >= 80) {
    return { label: "Strong fit", badgeClass: "bg-teal-50 text-teal-800 border-teal-200/80" };
  }
  if (score >= 60) {
    return { label: "Good fit", badgeClass: "bg-slate-100 text-slate-700 border-slate-200" };
  }
  return { label: "Fair fit", badgeClass: "bg-slate-100 text-slate-600 border-slate-200" };
}

function initial(value: string | null, fallback: string): string {
  return (value || fallback || "J").trim()[0]?.toUpperCase() ?? "J";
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
      <section className="card-elevated flex flex-col items-center px-6 py-12 text-center">
        <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
          <Sparkles size={22} aria-hidden="true" />
        </span>
        <h2 className="mt-4 text-lg font-semibold tracking-tight text-slate-950">No matches yet</h2>
        <p className="mt-1.5 max-w-md text-sm text-slate-500">
          Run discovery once your resume has been parsed. New roles will be scored against your
          profile and appear here.
        </p>
      </section>
    );
  }

  return (
    <section aria-labelledby="jobs-heading" className="card-elevated overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-slate-100 px-5 py-3.5 sm:px-6">
        <div className="flex items-center gap-2.5">
          <h2 id="jobs-heading" className="text-lg leading-tight font-semibold tracking-tight text-slate-900">
            Recommended jobs
          </h2>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-600">
            {total}
          </span>
        </div>
        <p className="hidden text-xs text-slate-400 sm:block">
          Showing {jobs.length} of {total}
        </p>
      </div>

      <ul className="divide-y divide-slate-100">
        {jobs.map((job) => {
          const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
          const tier = scoreTier(score);

          return (
            <li key={job.id}>
              <div className="flex items-center gap-2 py-4 pr-4 pl-5 sm:pr-6 sm:pl-6">
              <Link
                href={`/jobs/${job.id}`}
                className="flex min-w-0 flex-1 items-center gap-3.5 text-left transition-colors hover:opacity-90"
              >
                <span
                  aria-hidden="true"
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-teal-200/70 bg-teal-50 text-sm font-semibold text-teal-700"
                >
                  {initial(job.company, job.title)}
                </span>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-slate-900">{job.title}</p>
                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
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
                    {!job.company && !job.location && <span>\u2014</span>}
                  </div>
                </div>

                <span
                  className={`hidden shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold sm:inline-flex ${tier.badgeClass}`}
                >
                  {tier.label}
                </span>
                <span className="shrink-0 font-mono text-sm font-semibold text-slate-900">
                  {score}%
                </span>
              </Link>

                <a
                  href={job.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-teal-700 min-h-11 px-4 py-2.5 text-xs font-semibold text-white transition-colors duration-150 hover:bg-teal-800"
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