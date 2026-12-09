"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowRight, Loader2, RefreshCw } from "lucide-react";
import { ApiError, apiRequest } from "../../lib/api/client";
import type { DiscoveryRun, DiscoveryStats } from "./types";

const RUN_STATUS_STYLES: Record<string, { textClass: string; dotClass: string }> = {
  COMPLETED: { textClass: "text-teal-700", dotClass: "bg-teal-500" },
  FAILED: { textClass: "text-red-700", dotClass: "bg-red-500" },
  PROCESSING: { textClass: "text-amber-700", dotClass: "bg-amber-500" },
  PENDING: { textClass: "text-slate-700", dotClass: "bg-slate-400" },
};

function isActive(status: string | undefined): boolean {
  return status === "PENDING" || status === "PROCESSING";
}

export function DiscoveryPanel({
  resumeId,
  stats,
  onComplete,
}: {
  resumeId: string | null;
  stats: DiscoveryStats | null;
  onComplete: () => void;
}) {
  const [run, setRun] = useState<DiscoveryRun | null>(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const active = isActive(run?.status);

  async function start() {
    if (!resumeId || starting || active) return;
    setStarting(true);
    setError(null);
    try {
      const created = await apiRequest<DiscoveryRun>("/api/v1/jobs/discover", {
        method: "POST",
        body: { resume_id: resumeId },
      });
      setRun(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't start discovery.");
    } finally {
      setStarting(false);
    }
  }

  useEffect(() => {
    const runId = run?.id;
    if (!active || !runId) return;
    const id = setInterval(async () => {
      try {
        const updated = await apiRequest<DiscoveryRun>(`/api/v1/jobs/discovery/${runId}`, {
          method: "GET",
        });
        setRun(updated);
        if (!isActive(updated.status)) onComplete();
      } catch {
        // keep polling; the run row is the source of truth
      }
    }, 3000);
    return () => clearInterval(id);
  }, [active, run?.id, onComplete]);

  return (
    <section aria-labelledby="discovery-heading" className="card-elevated p-5 md:p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 id="discovery-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
            Job discovery
          </h2>
          <p className="mt-1 max-w-lg text-sm text-slate-600">
            Search verified sources and score new roles against your parsed resume.
          </p>
        </div>

        <button
          type="button"
          onClick={start}
          disabled={!resumeId || starting || active}
          className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-teal-700 min-h-11 px-4 py-2.5 text-sm font-semibold text-white transition-all duration-150 hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {starting || active ? (
            <Loader2 size={15} className="animate-spin" aria-hidden="true" />
          ) : (
            <RefreshCw size={15} aria-hidden="true" />
          )}
          {active ? "Running…" : starting ? "Starting…" : "Run discovery"}
        </button>
      </div>

      {!resumeId && (
        <p className="mt-4 flex flex-wrap items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800">
          Upload and parse a resume before running discovery.
          <Link href="/resumes" className="inline-flex items-center gap-1 font-semibold underline-offset-2 hover:underline">
            Go to resumes
            <ArrowRight size={12} aria-hidden="true" />
          </Link>
        </p>
      )}

      {error && (
        <p
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          {error}
        </p>
      )}

      {run && (
        <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span
              className={`inline-flex items-center gap-1.5 text-xs font-medium ${
                (RUN_STATUS_STYLES[run.status] ?? RUN_STATUS_STYLES.PENDING).textClass
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  (RUN_STATUS_STYLES[run.status] ?? RUN_STATUS_STYLES.PENDING).dotClass
                }`}
                aria-hidden="true"
              />
              {run.status}
            </span>
            <span className="font-mono text-xs text-slate-600">
              {run.jobs_found} jobs found · {run.matches_created} matches
            </span>
          </div>
          {run.error && <p className="mt-2 text-xs text-red-700">{run.error}</p>}
        </div>
      )}

      {stats && (
        <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 sm:grid-cols-3">
          <div>
            <dt className="text-xs text-slate-600">Jobs discovered</dt>
            <dd className="mt-1 font-mono text-lg text-black">{stats.jobs_discovered}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-600">Runs completed</dt>
            <dd className="mt-1 font-mono text-lg text-black">
              {stats.completed_runs}
              <span className="text-sm text-slate-400"> / {stats.total_runs}</span>
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-600">Last run</dt>
            <dd className="mt-1 text-sm text-slate-800">
              {stats.last_run_at
                ? new Date(stats.last_run_at).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                    year: "numeric",
                  })
                : "—"}
            </dd>
          </div>
        </dl>
      )}
    </section>
  );
}
