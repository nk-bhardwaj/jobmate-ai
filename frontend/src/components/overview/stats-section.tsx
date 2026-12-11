import Link from "next/link";
import { ArrowUpRight, Briefcase, FileText, Send, Sparkles } from "lucide-react";
import type { UserStats } from "./stats-types";

function scoreTier(score: number | null): { label: string; className: string } {
  if (score === null) return { label: "Not scored yet", className: "text-slate-600" };
  if (score >= 80) return { label: "Strong match quality", className: "text-teal-700" };
  if (score >= 60) return { label: "Good match quality", className: "text-sky-700" };
  return { label: "Low match quality", className: "text-amber-700" };
}

function Metric({
  icon: Icon,
  label,
  value,
  hint,
}: {
  icon: typeof Briefcase;
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-slate-700">
          <Icon size={16} aria-hidden="true" />
        </span>
        <p className="font-mono text-3xl leading-none font-semibold tracking-tight text-black tabular-nums">
          {value}
        </p>
      </div>
      <div>
        <p className="text-sm font-semibold text-black">{label}</p>
        <p className="mt-0.5 text-xs leading-relaxed text-slate-600">{hint}</p>
      </div>
    </div>
  );
}

function Gauge({ score }: { score: number | null }) {
  const value = Math.max(0, Math.min(100, score ?? 0));
  const radius = 54;
  const circumference = Math.PI * radius; // half circle
  const offset = circumference - (value / 100) * circumference;
  const tier = scoreTier(score);

  return (
    <div className="flex flex-col items-center gap-2">
      <svg viewBox="0 0 128 76" className="w-full max-w-[220px]" role="img" aria-label={`Top match score ${score ?? 0} percent`}>
        <path
          d="M 10 66 A 54 54 0 0 1 118 66"
          fill="none"
          strokeWidth="10"
          strokeLinecap="round"
          className="stroke-slate-100"
        />
        <path
          d="M 10 66 A 54 54 0 0 1 118 66"
          fill="none"
          strokeWidth="10"
          strokeLinecap="round"
          stroke="currentColor"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className={value >= 80 ? "text-teal-600" : value >= 60 ? "text-sky-500" : "text-amber-500"}
        />
        <text x="64" y="60" textAnchor="middle" className="fill-black font-mono text-[26px] font-semibold">
          {score !== null ? `${Math.round(score)}%` : "—"}
        </text>
      </svg>
      <p className={`text-xs font-medium ${tier.className}`}>{tier.label}</p>
    </div>
  );
}

function SplitBar({ average, top }: { average: number | null; top: number | null }) {
  return (
    <div className="flex w-full flex-col gap-2">
      <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
        <div
          className="absolute inset-y-0 left-0 rounded-full bg-slate-400/70"
          style={{ width: `${Math.max(0, Math.min(100, average ?? 0))}%` }}
        />
        <div
          className="absolute top-0 h-full w-0.5 rounded bg-teal-600"
          style={{ left: `${Math.max(0, Math.min(100, top ?? 0))}%` }}
        />
      </div>
      <div className="flex items-center justify-between text-xs text-slate-600">
        <span>
          Average{" "}
          <span className="font-mono font-semibold text-black">
            {average !== null ? `${Math.round(average)}%` : "—"}
          </span>
        </span>
        <span>
          Top{" "}
          <span className="font-mono font-semibold text-black">
            {top !== null ? `${Math.round(top)}%` : "—"}
          </span>
        </span>
      </div>
    </div>
  );
}

export function StatsSection({ stats }: { stats: UserStats }) {
  const { matches, discovery, resumes } = stats;
  const computed = `${resumes.analyzed}`;
  // Share of stored jobs that produced a match, a real ratio from real counts
  // and a plain-language read of discovery health.
  const coverage =
    discovery.jobs_discovered > 0
      ? Math.round((matches.total / discovery.jobs_discovered) * 100)
      : null;

  return (
    <section aria-labelledby="stats-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="stats-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
          Search health
        </h2>
        <p className="text-xs text-slate-600">
          Discovery found <span className="font-mono font-semibold text-black">{discovery.jobs_discovered.toLocaleString()}</span>{" "}
          jobs · <span className="font-mono font-semibold text-black">{matches.total}</span> scored
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Metric
          icon={Briefcase}
          label="Jobs discovered"
          value={discovery.jobs_discovered.toLocaleString()}
          hint={
            discovery.total_runs > 0
              ? `${discovery.completed_runs} of ${discovery.total_runs} runs completed`
              : "No runs yet — start discovery from Jobs"
          }
        />
        <Metric
          icon={Sparkles}
          label="Matches scored"
          value={matches.total.toLocaleString()}
          hint={
            matches.total > 0
              ? `${matches.relevant} relevant · ${matches.high_relevance} strong fits`
              : "Scores appear after your first run"
          }
        />
        <Metric
          icon={FileText}
          label="Resumes analyzed"
          value={computed}
          hint={`${resumes.total} in your dossier${resumes.total - resumes.analyzed > 0 ? ` · ${resumes.total - resumes.analyzed} pending` : ""}`}
        />
        <Metric
          icon={Send}
          label="Applications"
          value={stats.applications.total.toLocaleString()}
          hint={
            stats.applications.total > 0
              ? `${stats.applications.applied + stats.applications.interview + stats.applications.offer} in progress`
              : "Save a recommended job to start tracking"
          }
        />
      </div>

      <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-slate-200 bg-white p-5">
          <p className="self-start text-sm font-semibold text-black">Top match score</p>
          <Gauge score={matches.top_score} />
        </div>

        <div className="flex flex-col justify-between gap-5 rounded-2xl border border-slate-200 bg-white p-5">
          <div>
            <div className="flex items-baseline justify-between gap-2">
              <p className="text-sm font-semibold text-black">Match scores</p>
              <span className="font-mono text-xs text-slate-600">
                {coverage !== null ? `${coverage}% of jobs scored` : "no jobs yet"}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-600">
              Where your matches land between the lowest and highest fit.
            </p>
          </div>

          <SplitBar average={matches.average_score} top={matches.top_score} />

          <dl className="grid grid-cols-3 gap-3 border-t border-slate-100 pt-4 text-xs">
            <div>
              <dt className="text-slate-600">Relevant (70%+)</dt>
              <dd className="mt-0.5 font-mono text-base font-semibold text-black tabular-nums">
                {matches.relevant}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Strong fits (90%+)</dt>
              <dd className="mt-0.5 font-mono text-base font-semibold text-black tabular-nums">
                {matches.high_relevance}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Active runs</dt>
              <dd className="mt-0.5 flex items-center gap-1 font-mono text-base font-semibold text-black tabular-nums">
                {discovery.active_runs}
                {discovery.failed_runs > 0 && (
                  <span className="font-sans text-[11px] font-medium text-red-700">
                    · {discovery.failed_runs} failed
                  </span>
                )}
              </dd>
            </div>
          </dl>
        </div>
      </div>

      {matches.total === 0 && discovery.jobs_discovered > 0 && (
        <p className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <ArrowUpRight size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
          <span>
            Discovery stored jobs but none have been scored yet. Run discovery again with a parsed
            resume, or check{" "}
            <Link href="/resumes" className="font-semibold underline underline-offset-2">
              your resumes
            </Link>
            .
          </span>
        </p>
      )}
    </section>
  );
}
