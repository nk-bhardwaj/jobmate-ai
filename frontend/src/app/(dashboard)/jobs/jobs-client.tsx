"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ArrowRight } from "lucide-react";
import Link from "next/link";
import { ApiError, apiRequest } from "../../../lib/api/client";
import type { DiscoveryStats, RecommendedJob } from "../../../components/jobs/types";
import type { ApplicationList, ApplicationStatus } from "../../../components/applications/types";
import { DiscoveryPanel } from "../../../components/jobs/discovery-panel";
import { RecommendedJobsList } from "../../../components/jobs/recommended-jobs-list";

const RECOMMENDED_LIMIT = 20;

export default function JobsClient() {
  const [jobs, setJobs] = useState<RecommendedJob[] | null>(null);
  const [visibleCount, setVisibleCount] = useState(5);
  const [jobsError, setJobsError] = useState(false);
  const [resumeId, setResumeId] = useState<string | null>(null);
  const [stats, setStats] = useState<DiscoveryStats | null>(null);
  const [applicationStatuses, setApplicationStatuses] = useState<Map<string, ApplicationStatus>>(
    new Map(),
  );
  const [applicationsLoaded, setApplicationsLoaded] = useState(false);
  const [savingJobId, setSavingJobId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadJobs = useCallback(async () => {
    try {
      const data = await apiRequest<{ items: RecommendedJob[]; total: number }>(
        `/api/v1/jobs/recommended?limit=${RECOMMENDED_LIMIT}`,
        { method: "GET" },
      );
      setJobs(data.items);
      setVisibleCount(5);
      setJobsError(false);
    } catch {
      setJobsError(true);
    }
  }, []);

  const loadStats = useCallback(async () => {
    try {
      const data = await apiRequest<{ discovery: DiscoveryStats }>("/api/v1/stats", {
        method: "GET",
      });
      setStats(data.discovery);
    } catch {
      // stats are supplementary — ignore failures
    }
  }, []);

  const loadApplications = useCallback(async () => {
    try {
      const data = await apiRequest<ApplicationList>("/api/v1/applications", { method: "GET" });
      setApplicationStatuses(new Map(data.items.map((item) => [item.job.id, item.status])));
    } catch {
      // supplementary — Save still works and reports its own errors
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      apiRequest<{ items: RecommendedJob[]; total: number }>(
        `/api/v1/jobs/recommended?limit=${RECOMMENDED_LIMIT}`,
        { method: "GET" },
      ),
      apiRequest<{ resumes: { id: string; parse_status: string }[] }>("/api/v1/resumes", {
        method: "GET",
      }),
      apiRequest<{ discovery: DiscoveryStats }>("/api/v1/stats", { method: "GET" }),
      apiRequest<ApplicationList>("/api/v1/applications", { method: "GET" }),
    ]).then(([jobsResult, resumesResult, statsResult, applicationsResult]) => {
      if (cancelled) return;
      if (jobsResult.status === "fulfilled") {
        setJobs(jobsResult.value.items);
      } else {
        setJobsError(true);
      }
      if (resumesResult.status === "fulfilled") {
        const parsed = resumesResult.value.resumes.find((r) => r.parse_status === "COMPLETED");
        setResumeId(parsed?.id ?? null);
      }
      if (statsResult.status === "fulfilled") setStats(statsResult.value.discovery);
      if (applicationsResult.status === "fulfilled") {
        setApplicationStatuses(
          new Map(applicationsResult.value.items.map((item) => [item.job.id, item.status])),
        );
      }
      setApplicationsLoaded(true);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleDiscoveryComplete = useCallback(() => {
    loadJobs();
    loadStats();
  }, [loadJobs, loadStats]);

  async function saveJob(job: RecommendedJob) {
    setSavingJobId(job.id);
    setActionError(null);
    try {
      await apiRequest(`/api/v1/applications/jobs/${job.id}`, { method: "POST" });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 409)) {
        setActionError(error instanceof ApiError ? error.message : "Couldn't save this job.");
        setSavingJobId(null);
        return;
      }
    }
    setSavingJobId(null);
    setApplicationStatuses((prev) => {
      // A 409 means it was already tracked; the tracker page shows the real status.
      if (prev.has(job.id)) return prev;
      const next = new Map(prev);
      next.set(job.id, "SAVED");
      return next;
    });
    loadApplications();
  }

  return (
    <div className="flex w-full flex-col gap-6">
      <header>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight text-black sm:text-3xl">Jobs</h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Run discovery, then review roles matched to your resume. Expand any job for the match
          breakdown.
        </p>
      </header>

      {applicationsLoaded && <DiscoveryPanel resumeId={resumeId} stats={stats} onComplete={handleDiscoveryComplete} />}

      {actionError && (
        <p
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          {actionError}
        </p>
      )}

      {jobsError && (
        <div className="flex items-start justify-between gap-4 rounded-2xl border border-red-200 bg-red-50 p-5">
          <div className="flex items-start gap-3 text-red-900">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
            <div>
              <p className="text-sm font-semibold">Unable to load jobs</p>
              <p className="mt-0.5 text-xs text-red-700">
                Couldn&apos;t retrieve recommendations. Try again.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadJobs}
            className="min-h-11 shrink-0 rounded-xl border border-red-300 bg-white px-4 py-2.5 text-xs font-semibold text-red-700 transition-colors hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      )}

      {(jobs === null || !applicationsLoaded) && !jobsError && (
        <div className="card-elevated p-6">
          <div className="h-5 w-40 animate-pulse rounded-lg bg-slate-100" />
          <div className="mt-5 flex flex-col gap-3">
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
          </div>
        </div>
      )}

      {jobs !== null && !jobsError && applicationsLoaded && (
        <>
          {(() => {
            const feedJobs = jobs.filter(
              (job) => !applicationStatuses.has(job.id)
            );
            if (feedJobs.length === 0) {
              return (
                <section className="card-elevated p-5">
                  <div className="flex flex-col gap-1 border-y border-slate-100 py-6">
                    <h2 className="text-lg leading-tight font-semibold tracking-tight text-black">
                      All matches reviewed
                    </h2>
                    <p className="text-sm text-slate-800">
                      You&apos;ve tracked every recommended role. New discovery runs will bring fresh matches.
                    </p>
                  </div>
                </section>
              );
            }
            return (
              <>
                <RecommendedJobsList
                  jobs={feedJobs.slice(0, visibleCount)}
                  total={feedJobs.length}
                  savingJobId={savingJobId}
                  applicationStatuses={applicationStatuses}
                  onSave={saveJob}
                />
                <div className="flex flex-wrap items-center justify-center gap-3">
                  {feedJobs.length > visibleCount && (
                    <button
                      type="button"
                      onClick={() => setVisibleCount((count) => count + 5)}
                      className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-5 text-sm font-semibold text-black transition-colors hover:bg-slate-50 hover:text-black"
                    >
                      Show more jobs ({visibleCount} of {feedJobs.length})
                    </button>
                  )}
                  <Link
                    href="/applications"
                    className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl px-4 text-sm font-semibold text-teal-700 transition-colors hover:text-teal-900"
                  >
                    Open application tracker
                    <ArrowRight size={14} aria-hidden="true" />
                  </Link>
                </div>
              </>
            );
          })()}
        </>
      )}
    </div>
  );
}
