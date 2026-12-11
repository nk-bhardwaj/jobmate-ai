"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Building2, Check, MapPin } from "lucide-react";
import { ApiError } from "../../lib/api/client";
import { CompanyLogo } from "../jobs/company-logo";

export interface RecommendedJob {
  id: string;
  title: string;
  company: string | null;
  location: string | null;
  application_url: string;
  match: { relevance_score: number };
}

function scoreTier(score: number): { label: string; strokeClass: string; textClass: string } {
  if (score >= 80) return { label: "Strong fit", strokeClass: "text-teal-600", textClass: "text-teal-700" };
  if (score >= 60) return { label: "Good fit", strokeClass: "text-slate-800", textClass: "text-slate-700" };
  return { label: "Fair fit", strokeClass: "text-slate-500", textClass: "text-slate-800" };
}

function ScoreRing({ score, strokeClass }: { score: number; strokeClass: string }) {
  const radius = 16;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="relative flex h-11 w-11 shrink-0 items-center justify-center">
      <svg className="h-11 w-11 -rotate-90" viewBox="0 0 40 40" aria-hidden="true">
        <circle cx="20" cy="20" r={radius} fill="none" strokeWidth="3" className="stroke-slate-100" />
        <circle
          cx="20"
          cy="20"
          r={radius}
          fill="none"
          strokeWidth="3"
          strokeLinecap="round"
          stroke="currentColor"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className={strokeClass}
        />
      </svg>
      <span className="absolute font-mono text-[11px] font-semibold text-black">{score}%</span>
    </div>
  );
}

export function RecommendedSection({
  jobs,
  appliedJobIds,
  onSave,
  onSaved,
  onError,
}: {
  jobs: RecommendedJob[];
  appliedJobIds: Set<string>;
  /** Persist the job. Rejecting with a 409 is treated as already saved. */
  onSave: (job: RecommendedJob) => Promise<void>;
  onSaved: (job: RecommendedJob) => void;
  onError: (message: string) => void;
}) {
  const [savingId, setSavingId] = useState<string | null>(null);

  if (jobs.length === 0) return null;

  async function save(job: RecommendedJob) {
    setSavingId(job.id);
    try {
      await onSave(job);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 409)) {
        onError(error instanceof ApiError ? error.message : "Couldn't save this job.");
        setSavingId(null);
        return;
      }
    }
    setSavingId(null);
    onSaved(job);
  }

  return (
    <section aria-labelledby="recommended-heading" className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-4">
        <div className="flex items-baseline gap-2">
          <h2 id="recommended-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
            Recommended opportunities
          </h2>
          <span className="font-mono text-xs text-slate-500">{jobs.length}</span>
        </div>

        <Link
          href="/jobs"
          className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 transition-colors duration-150 hover:text-teal-900"
        >
          View all
          <ArrowRight size={13} aria-hidden="true" />
        </Link>
      </div>

      <ul className="divide-y divide-slate-100 border-y border-slate-100">
        {jobs.map((job) => {
          const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
          const tier = scoreTier(score);
          const saved = appliedJobIds.has(job.id);

          return (
            <li key={job.id}>
              <div className="flex items-center gap-2 py-3.5">
                <Link
                  href={`/jobs/${job.id}`}
                  className="flex min-w-0 flex-1 items-center gap-3 transition-colors duration-150 hover:opacity-90"
                >
                  <CompanyLogo
                    company={job.company}
                    fallback={job.title}
                    applicationUrl={job.application_url}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-black">{job.title}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-800">
                      {job.company && (
                        <span className="inline-flex items-center gap-1 truncate">
                          <Building2 size={12} className="text-slate-500" aria-hidden="true" />
                          {job.company}
                        </span>
                      )}
                      {job.location && (
                        <span className="inline-flex items-center gap-1 truncate">
                          <MapPin size={12} className="text-slate-500" aria-hidden="true" />
                          {job.location}
                        </span>
                      )}
                      {!job.company && !job.location && <span>—</span>}
                    </div>
                  </div>

                  <span className={`hidden text-xs font-medium sm:inline ${tier.textClass}`}>
                    {tier.label}
                  </span>
                  <ScoreRing score={score} strokeClass={tier.strokeClass} />
                </Link>

                {saved ? (
                  <Link
                    href="/applications"
                    className="inline-flex min-h-9 shrink-0 items-center gap-1 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-semibold text-teal-800 hover:bg-teal-100"
                  >
                    <Check size={13} aria-hidden="true" />
                    In tracker
                  </Link>
                ) : (
                  <button
                    type="button"
                    onClick={() => save(job)}
                    disabled={savingId === job.id}
                    className="inline-flex min-h-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-black transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {savingId === job.id ? "Saving…" : "Save"}
                  </button>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
