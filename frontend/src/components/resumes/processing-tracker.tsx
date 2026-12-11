"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Briefcase,
  Check,
  FileSearch,
  Loader2,
  Star,
  UploadCloud,
} from "lucide-react";
import { apiRequest } from "../../lib/api/client";
import type { RecommendedJob } from "../jobs/types";
import type { ApplicationList, ApplicationStatus } from "../applications/types";
import { ApplicationStatusBadge } from "../applications/status-badge";

interface ResumeSummary {
  id: string;
  parse_status: string;
}

interface DiscoveryRun {
  id: string;
  status: string;
  jobs_found: number;
  matches_created: number;
  error: string | null;
}

const POLL_MS = 2500;
const ACTIVE = new Set(["PENDING", "PROCESSING"]);

type StepState = "idle" | "active" | "done" | "error";

type StepStatus =
  | { state: "idle" }
  | { state: "active"; detail: string }
  | { state: "done"; detail: string }
  | { state: "error"; detail: string };

function StepIcon({ state }: { state: StepState }) {
  if (state === "done") {
    return (
      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-600 text-white">
        <Check size={16} aria-hidden="true" />
      </span>
    );
  }
  if (state === "active") {
    return (
      <span className="flex h-9 w-9 items-center justify-center rounded-full border-2 border-teal-600 bg-white text-teal-700">
        <Loader2 size={15} className="animate-spin" aria-hidden="true" />
      </span>
    );
  }
  if (state === "error") {
    return (
      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-red-600 text-white">
        <AlertCircle size={16} aria-hidden="true" />
      </span>
    );
  }
  return (
    <span className="flex h-9 w-9 items-center justify-center rounded-full border-2 border-slate-200 bg-white text-slate-400">
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
    </span>
  );
}

function Step({
  title,
  icon,
  iconState,
  status,
  last,
}: {
  title: string;
  icon: typeof UploadCloud;
  iconState: StepState;
  status: StepStatus;
  last?: boolean;
}) {
  const Icon = icon;
  return (
    <li className="relative flex gap-3.5 pb-5 last:pb-0">
      {!last && (
        <span
          className={`absolute top-9 bottom-0 left-[17px] w-0.5 rounded ${
            iconState === "done" ? "bg-teal-300" : "bg-slate-200"
          }`}
          aria-hidden="true"
        />
      )}
      <StepIcon state={iconState} />
      <div className={`min-w-0 flex-1 pt-1.5 ${iconState === "idle" ? "opacity-60" : ""}`}>
        <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-black">
          <Icon size={13} className="text-slate-500" aria-hidden="true" />
          {title}
        </p>
        {status.state !== "idle" && (
          <p
            className={`mt-0.5 text-xs leading-relaxed ${
              status.state === "error"
                ? "text-red-700"
                : status.state === "active"
                  ? "text-teal-800"
                  : "text-slate-600"
            }`}
            aria-live={status.state === "active" ? "polite" : undefined}
          >
            {status.detail}
          </p>
        )}
      </div>
    </li>
  );
}

export function ProcessingTracker({
  resume,
  onReady,
}: {
  resume: ResumeSummary;
  onReady?: () => void;
}) {
  const [parseStatus, setParseStatus] = useState(resume.parse_status);
  const [run, setRun] = useState<DiscoveryRun | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [feed, setFeed] = useState<RecommendedJob[]>([]);
  const [appliedJobIds, setAppliedJobIds] = useState<Set<string>>(new Set());
  const [statuses, setStatuses] = useState<Map<string, ApplicationStatus>>(new Map());
  const discoveryStarted = useRef(false);
  const readyNotified = useRef(false);

  const startDiscovery = useCallback(async (resumeId: string) => {
    try {
      const created = await apiRequest<DiscoveryRun>("/api/v1/jobs/discover", {
        method: "POST",
        body: { resume_id: resumeId },
      });
      setRun(created);
      setRunError(null);
    } catch {
      setRunError("Couldn't start job discovery. Retry in a moment.");
    }
  }, []);

  // Poll resume parsing; kick off discovery as soon as parsing completes.
  useEffect(() => {
    if (!ACTIVE.has(parseStatus)) return;
    const id = setInterval(async () => {
      try {
        const data = await apiRequest<{ resumes: ResumeSummary[] }>("/api/v1/resumes", {
          method: "GET",
        });
        const latest = data.resumes.find((item) => item.id === resume.id);
        if (latest) setParseStatus(latest.parse_status);
      } catch {
        // keep polling; the resume row is the source of truth
      }
    }, POLL_MS);
    return () => clearInterval(id);
  }, [parseStatus, resume.id]);

  useEffect(() => {
    if (parseStatus !== "COMPLETED" || discoveryStarted.current) return;
    discoveryStarted.current = true;
    void startDiscovery(resume.id);
  }, [parseStatus, resume.id, startDiscovery]);

  // Poll the discovery run until it settles, then load real results.
  useEffect(() => {
    if (!run || !ACTIVE.has(run.status)) return;
    const id = setInterval(async () => {
      try {
        const updated = await apiRequest<DiscoveryRun>(`/api/v1/jobs/discovery/${run.id}`, {
          method: "GET",
        });
        setRun(updated);
      } catch {
        // keep polling; the run row is the source of truth
      }
    }, POLL_MS);
    return () => clearInterval(id);
  }, [run]);

  const discoveryDone = run !== null && run.status === "COMPLETED";
  useEffect(() => {
    if (!discoveryDone) return;
    let cancelled = false;
    Promise.allSettled([
      apiRequest<{ items: RecommendedJob[] }>("/api/v1/jobs/recommended?limit=3", {
        method: "GET",
      }),
      apiRequest<ApplicationList>("/api/v1/applications", { method: "GET" }),
    ]).then(([jobsResult, appResult]) => {
      if (cancelled) return;
      if (jobsResult.status === "fulfilled") setFeed(jobsResult.value.items);
      if (appResult.status === "fulfilled") {
        const items = appResult.value.items;
        setAppliedJobIds(new Set(items.map((item) => item.job.id)));
        setStatuses(new Map(items.map((item) => [item.job.id, item.status])));
      }
      if (!readyNotified.current) {
        readyNotified.current = true;
        onReady?.();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [discoveryDone, onReady]);

  const parseFailed = parseStatus === "FAILED";
  const runFailed = run?.status === "FAILED" || runError !== null;
  const allDone = discoveryDone && !runFailed;
  const [collapsed, setCollapsed] = useState(false);

  const uploadStatus: StepStatus = { state: "done", detail: "Resume received and stored." };

  const parseState: StepState = parseFailed ? "error" : parseStatus === "COMPLETED" ? "done" : "active";
  const parseStep: StepStatus = parseFailed
    ? { state: "error", detail: "We couldn't read this file. Re-upload it or try a DOCX." }
    : parseStatus === "COMPLETED"
      ? { state: "done", detail: "Skills and experience extracted." }
      : { state: "active", detail: "Reading your resume — skills, roles, years of experience." };

  const discoveryState: StepState = runFailed
    ? "error"
    : discoveryDone
      ? "done"
      : parseStatus === "COMPLETED"
        ? "active"
        : "idle";
  const discoveryStep: StepStatus = runFailed
    ? {
        state: "error",
        detail: run?.error ?? runError ?? "Discovery failed. Try again.",
      }
    : discoveryDone
      ? {
          state: "done",
          detail: `Found ${run.jobs_found} jobs and scored ${run.matches_created} against your resume.`,
        }
      : parseStatus === "COMPLETED"
        ? {
            state: "active",
            detail: run
              ? `Scanning verified sources… found ${run.jobs_found} so far.`
              : "Starting the search for matching roles…",
          }
        : { state: "idle" };

  const strongFits = feed.filter((job) => job.match.relevance_score >= 80).length;

  return (
    <section
      aria-labelledby="processing-heading"
      className="card-elevated overflow-hidden"
      data-resume-id={resume.id}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-3.5">
        <h2
          id="processing-heading"
          className="text-sm font-semibold tracking-tight text-black"
        >
          {allDone ? "Your results are ready" : "Working on your resume"}
        </h2>
        {!allDone && !parseFailed && !runFailed && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-teal-700">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-teal-400 opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-teal-600" />
            </span>
            Live
          </span>
        )}
      </div>

      <div className="px-5 py-5">
        {/* Keep the card compact once results are in; the matches take over. */}
        {!allDone && (
          <ol className="flex flex-col" aria-label="Resume processing steps">
            <Step title="Resume uploaded" icon={UploadCloud} iconState="done" status={uploadStatus} />
            <Step
              title="Reading your resume"
              icon={FileSearch}
              iconState={parseState}
              status={parseStep}
            />
            <Step
              title="Searching for jobs"
              icon={Briefcase}
              iconState={discoveryState}
              status={discoveryStep}
              last
            />
          </ol>
        )}
        {allDone && (
          <p className="flex items-center gap-2 text-sm text-slate-700">
            <Check size={15} className="text-teal-600" aria-hidden="true" />
            Resume analyzed. Here are the jobs Northline found for you.
          </p>
        )}

        {parseFailed && (
          <Link
            href="/resumes"
            className="mt-2 inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-red-200 bg-white px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50"
          >
            Go to My Resumes
            <ArrowRight size={12} aria-hidden="true" />
          </Link>
        )}

        {runFailed && parseStatus === "COMPLETED" && (
          <button
            type="button"
            onClick={() => {
              discoveryStarted.current = false;
              setRun(null);
              setRunError(null);
              void startDiscovery(resume.id);
            }}
            className="mt-2 inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-red-200 bg-white px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50"
          >
            Retry job search
          </button>
        )}
      </div>

      {allDone ? (
        <div className="px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-slate-700">
              <span className="font-mono font-semibold text-black">
                {run?.jobs_found ?? 0}
              </span>{" "}
              jobs found ·{" "}
              <span className="font-mono font-semibold text-black">
                {run?.matches_created ?? 0}
              </span>{" "}
              matches scored
            </p>
            <button
              type="button"
              onClick={() => setCollapsed((value) => !value)}
              className="text-xs font-semibold text-teal-700 hover:text-teal-900"
              aria-expanded={!collapsed}
            >
              {collapsed ? "Show new jobs" : "Hide new jobs"}
            </button>
          </div>
          {!collapsed && (
            <div className="mt-3">
          {feed.length === 0 ? (
            <p className="text-xs text-slate-700">
              No matches were scored yet. This usually means the resume needs more detail — add
              skills or roles in My Resumes.
            </p>
          ) : (
            <>
              <p className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
                <Star size={13} className="text-teal-600" aria-hidden="true" />
                Top matches · {strongFits} strong fit{strongFits === 1 ? "" : "s"}
              </p>
              <ul className="mt-3 flex flex-col gap-2">
                {feed.map((job) => {
                  const status = statuses.get(job.id);
                  const score = Math.max(0, Math.min(100, Math.round(job.match.relevance_score)));
                  return (
                    <li
                      key={job.id}
                      className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5"
                    >
                      <div className="min-w-0 flex-1">
                        <Link
                          href={`/jobs/${job.id}`}
                          className="truncate text-sm font-semibold text-black hover:underline"
                        >
                          {job.title}
                        </Link>
                        <p className="truncate text-xs text-slate-700">
                          {[job.company, job.location].filter(Boolean).join(" · ") || "—"}
                        </p>
                      </div>
                      {status ? (
                        <ApplicationStatusBadge status={status} />
                      ) : (
                        <span className="font-mono text-sm font-semibold text-black">{score}%</span>
                      )}
                    </li>
                  );
                })}
              </ul>
              <div className="mt-3 flex flex-wrap items-center gap-4">
                <Link
                  href="/jobs"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-900"
                >
                  View all recommendations
                  <ArrowRight size={12} aria-hidden="true" />
                </Link>
                {appliedJobIds.size > 0 && (
                  <Link
                    href="/applications"
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-900"
                  >
                    Open tracker
                    <ArrowRight size={12} aria-hidden="true" />
                  </Link>
                )}
              </div>
            </>
          )}
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
