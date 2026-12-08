"use client";

import { useState } from "react";
import {
  Building2,
  ChevronDown,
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
    return { label: "Good fit", badgeClass: "bg-sky-50 text-sky-800 border-sky-200/80" };
  }
  return { label: "Fair fit", badgeClass: "bg-slate-100 text-slate-600 border-slate-200" };
}

function initial(value: string | null, fallback: string): string {
  return (value || fallback || "J").trim()[0]?.toUpperCase() ?? "J";
}

function formatSalary(job: RecommendedJob): string | null {
  if (job.salary_min == null && job.salary_max == null) return null;
  const currency = job.currency ? `${job.currency} ` : "";
  const fmt = (n: number) => `${currency}${Math.round(n).toLocaleString()}`;
  const range =
    job.salary_min != null && job.salary_max != null
      ? `${fmt(job.salary_min)} – ${fmt(job.salary_max)}`
      : fmt((job.salary_min ?? job.salary_max) as number);
  return `${range}${job.salary_period ? ` / ${job.salary_period}` : ""}`;
}

function SkillChips({ skills, tone }: { skills: string[]; tone: "match" | "missing" }) {
  if (skills.length === 0) return null;
  const className =
    tone === "match"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
      : "border-amber-200 bg-amber-50 text-amber-800";
  return (
    <div className="flex flex-wrap gap-1.5">
      {skills.map((skill) => (
        <span key={skill} className={`rounded-full border px-2.5 py-0.5 text-xs ${className}`}>
          {skill}
        </span>
      ))}
    </div>
  );
}

export function RecommendedJobsList({
  jobs,
  total,
}: {
  jobs: RecommendedJob[];
  total: number;
}) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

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
          <h2 id="jobs-heading" className="text-base font-semibold tracking-tight text-slate-900">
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
          const expanded = expandedId === job.id;
          const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
          const tier = scoreTier(score);
          const salary = formatSalary(job);

          return (
            <li key={job.id} className={expanded ? "bg-slate-50/40" : undefined}>
              <button
                type="button"
                onClick={() => setExpandedId(expanded ? null : job.id)}
                aria-expanded={expanded}
                className="flex w-full items-center gap-3.5 px-5 py-4 text-left sm:px-6"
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
                    {!job.company && !job.location && <span>—</span>}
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
                <ChevronDown
                  size={16}
                  className={`shrink-0 text-slate-400 transition-transform duration-200 ${
                    expanded ? "rotate-180" : ""
                  }`}
                  aria-hidden="true"
                />
              </button>

              {expanded && (
                <div className="flex flex-col gap-4 border-t border-slate-100 bg-slate-50/60 px-5 py-4 sm:px-6">
                  {job.match.explanation && (
                    <p className="text-sm leading-relaxed text-slate-600">{job.match.explanation}</p>
                  )}

                  {job.match.experience_assessment && (
                    <p className="text-sm leading-relaxed text-slate-600">
                      {job.match.experience_assessment}
                    </p>
                  )}

                  {job.match.matching_skills.length > 0 && (
                    <div>
                      <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                        Matching skills
                      </p>
                      <div className="mt-2">
                        <SkillChips skills={job.match.matching_skills} tone="match" />
                      </div>
                    </div>
                  )}

                  {job.match.missing_skills.length > 0 && (
                    <div>
                      <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                        Missing skills
                      </p>
                      <div className="mt-2">
                        <SkillChips skills={job.match.missing_skills} tone="missing" />
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                      {salary && <span className="font-mono">{salary}</span>}
                      <span className="capitalize">{job.employment_type.replace(/_/g, " ")}</span>
                      {job.provider && <span className="text-slate-400">via {job.provider}</span>}
                    </div>
                    <a
                      href={job.application_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition-colors duration-150 hover:bg-teal-800"
                    >
                      Apply
                      <ExternalLink size={13} aria-hidden="true" />
                    </a>
                  </div>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
