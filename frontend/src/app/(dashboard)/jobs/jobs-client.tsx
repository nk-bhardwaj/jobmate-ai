"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { apiRequest } from "../../../lib/api/client";
import type { DiscoveryStats, RecommendedJob } from "../../../components/jobs/types";
import { DiscoveryPanel } from "../../../components/jobs/discovery-panel";
import { RecommendedJobsList } from "../../../components/jobs/recommended-jobs-list";

const RECOMMENDED_LIMIT = 20;

export default function JobsClient() {
  const [jobs, setJobs] = useState<RecommendedJob[] | null>(null);
  const [total, setTotal] = useState(0);
  const [visibleCount, setVisibleCount] = useState(5);
  const [jobsError, setJobsError] = useState(false);
  const [resumeId, setResumeId] = useState<string | null>(null);
  const [stats, setStats] = useState<DiscoveryStats | null>(null);

  const loadJobs = useCallback(async () => {
    try {
      const data = await apiRequest<{ items: RecommendedJob[]; total: number }>(
        `/api/v1/jobs/recommended?limit=${RECOMMENDED_LIMIT}`,
        { method: "GET" },
      );
      setJobs(data.items);
      setTotal(data.total);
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
    ]).then(([jobsResult, resumesResult, statsResult]) => {
      if (cancelled) return;
      if (jobsResult.status === "fulfilled") {
        setJobs(jobsResult.value.items);
        setTotal(jobsResult.value.total);
      } else {
        setJobsError(true);
      }
      if (resumesResult.status === "fulfilled") {
        const parsed = resumesResult.value.resumes.find((r) => r.parse_status === "COMPLETED");
        setResumeId(parsed?.id ?? null);
      }
      if (statsResult.status === "fulfilled") setStats(statsResult.value.discovery);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleDiscoveryComplete = useCallback(() => {
    loadJobs();
    loadStats();
  }, [loadJobs, loadStats]);

  return (
    <div className="flex w-full flex-col gap-6">
      <header>
        <h1 className="text-2xl leading-tight font-semibold tracking-tight text-slate-950 sm:text-3xl">Jobs</h1>
        <p className="mt-1.5 text-sm text-slate-500">
          Run discovery, then review roles matched to your resume. Expand any job for the match
          breakdown.
        </p>
      </header>

      <DiscoveryPanel resumeId={resumeId} stats={stats} onComplete={handleDiscoveryComplete} />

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

      {jobs === null && !jobsError && (
        <div className="card-elevated p-6">
          <div className="h-5 w-40 animate-pulse rounded-lg bg-slate-100" />
          <div className="mt-5 flex flex-col gap-3">
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
          </div>
        </div>
      )}

      {jobs !== null && !jobsError && (
        <>
          <RecommendedJobsList jobs={jobs.slice(0, visibleCount)} total={total} />
          {jobs.length > visibleCount && (
            <button
              type="button"
              onClick={() => setVisibleCount((count) => count + 5)}
              className="inline-flex min-h-11 items-center justify-center gap-2 self-center rounded-xl border border-slate-200 bg-white px-5 text-sm font-semibold text-slate-800 transition-colors hover:bg-slate-50 hover:text-slate-950"
            >
              Show more jobs ({visibleCount} of {jobs.length})
            </button>
          )}
        </>
      )}
    </div>
  );
}
