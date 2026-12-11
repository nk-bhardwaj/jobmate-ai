"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ArrowRight, ChevronRight, MapPin } from "lucide-react";
import { apiRequest } from "../../../lib/api/client";
import { ApplicationStatusBadge } from "../../../components/applications/status-badge";
import {
  APPLICATION_STATUSES,
  STATUS_STYLES,
  type Application,
  type ApplicationList,
  type ApplicationStatus,
} from "../../../components/applications/types";
import { CompanyLogo } from "../../../components/jobs/company-logo";

type Filter = ApplicationStatus | "ALL";

const STAT_ORDER: { key: ApplicationStatus; label: string }[] = [
  { key: "SAVED", label: "Saved" },
  { key: "APPLIED", label: "Applied" },
  { key: "INTERVIEW", label: "Interview" },
  { key: "OFFER", label: "Offers" },
  { key: "REJECTED", label: "Rejected" },
];

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export default function ApplicationsClient() {
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [stats, setStats] = useState<Record<string, number>>({});
  const [loadError, setLoadError] = useState(false);
  const [filter, setFilter] = useState<Filter>("ALL");

  const load = useCallback(async () => {
    try {
      const data = await apiRequest<ApplicationList>("/api/v1/applications", { method: "GET" });
      setApplications(data.items);
      setStats(data.stats);
      setLoadError(false);
    } catch {
      setLoadError(true);
    }
  }, []);

  useEffect(() => {
    queueMicrotask(() => load());
  }, [load]);

  const visible =
    applications === null
      ? null
      : filter === "ALL"
        ? applications
        : applications.filter((item) => item.status === filter);

  return (
    <div className="flex w-full flex-col gap-6">
      <header>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight text-black sm:text-3xl">
          Applications
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Every saved role and where it stands. Open one to update details or its cover letter.
        </p>
      </header>

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {STAT_ORDER.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(filter === key ? "ALL" : key)}
            className={`rounded-2xl border p-4 text-left transition-colors ${
              filter === key
                ? "border-teal-300 bg-teal-50/60"
                : "border-slate-200 bg-white hover:bg-slate-50"
            }`}
          >
            <dt className="text-xs font-medium text-slate-600">{label}</dt>
            <dd className="mt-1 font-mono text-2xl font-semibold text-black tabular-nums">
              {(stats[key] ?? 0).toLocaleString()}
            </dd>
          </button>
        ))}
      </dl>

      <div className="flex flex-wrap items-center gap-2">
        {(["ALL", ...APPLICATION_STATUSES] as Filter[]).map((value) => {
          const active = filter === value;
          return (
            <button
              key={value}
              type="button"
              onClick={() => setFilter(value)}
              aria-pressed={active}
              className={`min-h-9 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? "border-teal-700 bg-teal-700 text-white"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {value === "ALL" ? "All" : STATUS_STYLES[value].label}
            </button>
          );
        })}
      </div>

      {loadError && (
        <div className="flex items-start justify-between gap-4 rounded-2xl border border-red-200 bg-red-50 p-5">
          <div className="flex items-start gap-3 text-red-900">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
            <p className="text-sm">Unable to load applications. Try again.</p>
          </div>
          <button
            type="button"
            onClick={load}
            className="min-h-11 shrink-0 rounded-xl border border-red-300 bg-white px-4 py-2.5 text-xs font-semibold text-red-700 transition-colors hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      )}

      {applications === null && !loadError && (
        <div className="card-elevated p-6">
          <div className="flex flex-col gap-2">
            <div className="h-14 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-14 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-14 animate-pulse rounded-xl bg-slate-100" />
          </div>
        </div>
      )}

      {visible !== null && visible.length === 0 && (
        <section className="flex flex-col items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 px-6 py-12 text-center">
          <h2 className="text-lg leading-tight font-semibold tracking-tight text-black">
            {applications && applications.length > 0
              ? "Nothing with this status"
              : "No applications yet"}
          </h2>
          <p className="max-w-sm text-sm text-slate-700">
            {applications && applications.length > 0
              ? "Clear the filter or pick another status."
              : "Save a recommended job from the Jobs page to start tracking it here."}
          </p>
          <Link
            href="/jobs"
            className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-teal-700 hover:text-teal-900"
          >
            Browse recommended jobs
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </section>
      )}

      {visible !== null && visible.length > 0 && (
        <ul className="divide-y divide-slate-100 overflow-hidden rounded-2xl border border-slate-200 bg-white">
          {visible.map((application) => (
            <li key={application.id}>
              <Link
                href={`/applications/${application.id}`}
                className="flex items-center gap-3 px-4 py-3.5 transition-colors hover:bg-slate-50/70 sm:px-5"
              >
                <CompanyLogo
                  company={application.job.company}
                  fallback={application.job.title}
                  applicationUrl={application.application_url}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-black">{application.job.title}</p>
                  <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-slate-600">
                    {application.job.company && <span className="truncate">{application.job.company}</span>}
                    {application.job.location && (
                      <span className="inline-flex items-center gap-1 truncate">
                        <MapPin size={11} aria-hidden="true" />
                        {application.job.location}
                      </span>
                    )}
                    <span>Applied {formatDate(application.applied_at)}</span>
                  </div>
                </div>
                <ApplicationStatusBadge status={application.status} />
                <ChevronRight size={15} className="shrink-0 text-slate-400" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
