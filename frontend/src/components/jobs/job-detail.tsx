"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowLeft, Building2, ExternalLink, MapPin } from "lucide-react";
import { apiRequest } from "../../lib/api/client";
import type { JobDetail } from "./types";
import { JobDescription } from "./job-description";

function ScoreRing({ score, strokeClass }: { score: number; strokeClass: string }) {
  const radius = 16;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;

  return (
    <div className="relative flex h-14 w-14 shrink-0 items-center justify-center">
      <svg className="h-14 w-14 -rotate-90" viewBox="0 0 40 40" aria-hidden="true">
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
      <span className="absolute font-mono text-[12px] font-semibold text-slate-900">
        {score}%
      </span>
    </div>
  );
}

function scoreTier(score: number): { label: string; strokeClass: string; badgeClass: string } {
  if (score >= 80) {
    return {
      label: "Strong fit",
      strokeClass: "text-teal-600",
      badgeClass: "bg-teal-50 text-teal-800 border-teal-200/80",
    };
  }
  if (score >= 60) {
    return {
      label: "Good fit",
      strokeClass: "text-slate-500",
      badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
    };
  }
  return {
    label: "Fair fit",
    strokeClass: "text-slate-400",
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
  };
}

function formatDate(value: string | null): string | null {
  if (!value) return null;
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatSalary(job: JobDetail): string | null {
  if (job.salary_min == null && job.salary_max == null) return null;
  const currency = job.currency ? `${job.currency} ` : "";
  const fmt = (n: number) => `${currency}${Math.round(n).toLocaleString()}`;
  const range =
    job.salary_min != null && job.salary_max != null
      ? `${fmt(job.salary_min)} \u2013 ${fmt(job.salary_max)}`
      : fmt((job.salary_min ?? job.salary_max) as number);
  return `${range}${job.salary_period ? ` / ${job.salary_period}` : ""}`;
}

function SkillChips({ skills, tone }: { skills: string[]; tone: "match" | "missing" }) {
  if (skills.length === 0) return null;
  const className =
    tone === "match"
      ? "border-teal-200 bg-teal-50 text-teal-800"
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

export function JobDetailClient({ jobId }: { jobId: string }) {
  const [job, setJob] = useState<JobDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiRequest<JobDetail>(`/api/v1/jobs/${jobId}`, { method: "GET" })
      .then((data) => {
        if (!cancelled) setJob(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load job details");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  if (loading) {
    return (
      <div className="flex flex-col gap-6">
        <div className="flex items-center gap-3">
          <Link
            href="/jobs"
            className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900"
            aria-label="Back to jobs"
          >
            <ArrowLeft size={18} aria-hidden="true" />
          </Link>
          <div className="h-5 w-64 animate-pulse rounded-lg bg-slate-100" />
        </div>
        <div className="card-elevated p-6 space-y-4">
          <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="flex flex-col gap-6">
        <div className="flex items-center gap-3">
          <Link
            href="/jobs"
            className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900"
            aria-label="Back to jobs"
          >
            <ArrowLeft size={18} aria-hidden="true" />
          </Link>
        </div>
        <div className="card-elevated flex flex-col items-center gap-3.5 px-6 py-12 text-center text-red-900">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-red-50">
            <AlertCircle size={22} className="text-red-600" aria-hidden="true" />
          </div>
          <h2 className="text-lg font-semibold tracking-tight">Unable to load job</h2>
          <p className="max-w-md text-sm text-red-700">{error ?? "Job not found."}</p>
          <Link
            href="/jobs"
            className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-teal-800"
          >
            <ArrowLeft size={15} aria-hidden="true" />
            Back to jobs
          </Link>
        </div>
      </div>
    );
  }

  const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
  const tier = scoreTier(score);
  const salary = formatSalary(job);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-3">
        <Link
          href="/jobs"
          className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900"
          aria-label="Back to jobs"
        >
          <ArrowLeft size={18} aria-hidden="true" />
        </Link>
        <div className="min-w-0">
          <p className="text-xs font-medium text-slate-500">Job details</p>
        </div>
      </div>

      <article className="card-elevated overflow-hidden">
        <div className="border-b border-slate-100 bg-slate-50/80 px-6 py-5 sm:px-8">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <h1 className="text-2xl leading-tight font-semibold tracking-tight text-slate-950 sm:text-3xl">
                {job.title}
              </h1>
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-500">
                {job.company && (
                  <span className="inline-flex items-center gap-1 truncate">
                    <Building2 size={14} className="text-slate-400" aria-hidden="true" />
                    {job.company}
                  </span>
                )}
                {job.location && (
                  <span className="inline-flex items-center gap-1 truncate">
                    <MapPin size={14} className="text-slate-400" aria-hidden="true" />
                    {job.location}
                  </span>
                )}
                {!job.company && !job.location && <span>\u2014</span>}
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-4">
              <ScoreRing score={score} strokeClass={tier.strokeClass} />
              <div className="hidden text-right sm:block">
                <span className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold ${tier.badgeClass}`}>
                  {tier.label}
                </span>
              </div>
              <a
                href={job.application_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-teal-800"
              >
                Apply
                <ExternalLink size={14} aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>

        <div className="p-6 sm:p-8 space-y-6">
          {/* Job metadata */}
          <section aria-labelledby="metadata-heading" className="rounded-xl border border-slate-100 bg-slate-50/80 p-4">
            <h2 id="metadata-heading" className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
              Job details
            </h2>
            <dl className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {salary && (
                <div>
                  <dt className="text-xs font-medium text-slate-500">Salary</dt>
                  <dd className="mt-0.5 font-mono text-sm font-semibold text-slate-900">{salary}</dd>
                </div>
              )}
              <div>
                <dt className="text-xs font-medium text-slate-500">Employment type</dt>
                <dd className="mt-0.5 capitalize text-sm text-slate-900">{job.employment_type.replace(/_/g, " ")}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Posted</dt>
                <dd className="mt-0.5 font-mono text-sm text-slate-900">{formatDate(job.posted_at) ?? "\u2014"}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Source</dt>
                <dd className="mt-0.5 text-sm text-slate-900 capitalize">{job.provider}</dd>
              </div>
            </dl>
          </section>

          {/* Skills */}
          <section aria-labelledby="skills-heading" className="divide-y divide-slate-100">
            <h2 id="skills-heading" className="text-lg leading-tight font-semibold tracking-tight text-slate-900">
              Skill alignment
            </h2>

            <div className="mt-4 grid gap-6 sm:grid-cols-2">
              <div>
                <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                  Matching skills
                </p>
                <div className="mt-2">
                  {job.match.matching_skills.length > 0 ? (
                    <SkillChips skills={job.match.matching_skills} tone="match" />
                  ) : (
                    <p className="mt-1 text-sm text-slate-500">No matching skills identified</p>
                  )}
                </div>
              </div>

              <div>
                <p className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                  Missing skills
                </p>
                <div className="mt-2">
                  {job.match.missing_skills.length > 0 ? (
                    <SkillChips skills={job.match.missing_skills} tone="missing" />
                  ) : (
                    <p className="mt-1 text-sm text-slate-500">No missing skills identified</p>
                  )}
                </div>
              </div>
            </div>
          </section>

          {/* Job description */}
          {job.description && (
            <section aria-labelledby="description-heading">
              <h2 id="description-heading" className="text-lg leading-tight font-semibold tracking-tight text-slate-900">
                Description
              </h2>
              <div className="mt-3">
                <JobDescription text={job.description} />
              </div>
            </section>
          )}

          {/* Match analysis */}
          {(job.match.explanation || job.match.experience_assessment) && (
            <section
              aria-labelledby="match-heading"
              className="rounded-xl border border-teal-100 bg-teal-50/40 p-5"
            >
              <h2
                id="match-heading"
                className="text-xs font-semibold tracking-wider text-teal-800 uppercase"
              >
                Match analysis
              </h2>
              <div className="mt-3 flex flex-col gap-4">
                {job.match.explanation && (
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">Why this matches</h3>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">
                      {job.match.explanation}
                    </p>
                  </div>
                )}
                {job.match.experience_assessment && (
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">Experience assessment</h3>
                    <p className="mt-1 text-sm leading-relaxed text-slate-600">
                      {job.match.experience_assessment}
                    </p>
                  </div>
                )}
              </div>
            </section>
          )}
        </div>
      </article>
    </div>
  );
}