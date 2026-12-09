import { FileCheck2, Radar, Target } from "lucide-react";

export interface UserStats {
  user_id: string;
  member_since: string | null;
  resumes: {
    total: number;
    analyzed: number;
    pending: number;
    processing: number;
    failed: number;
  };
  discovery: {
    jobs_discovered: number;
    total_runs: number;
    completed_runs: number;
    failed_runs: number;
    active_runs: number;
    last_run_at: string | null;
  };
  matches: {
    total: number;
    relevant: number;
    high_relevance: number;
    average_score: number | null;
    top_score: number | null;
    last_matched_at: string | null;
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

function ratioPercent(numerator: number, denominator: number): number | null {
  if (denominator <= 0) return null;
  return Math.max(0, Math.min(100, Math.round((numerator / denominator) * 100)));
}

export function StatsSection({ stats }: { stats: UserStats }) {
  const primary = [
    {
      label: "Jobs discovered",
      value: stats.discovery.jobs_discovered,
      hint: `${stats.discovery.completed_runs} of ${stats.discovery.total_runs} runs completed`,
      progress: ratioPercent(stats.discovery.completed_runs, stats.discovery.total_runs),
      icon: Radar,
      iconBg: "bg-teal-50 text-teal-700",
      barColor: "bg-teal-600",
    },
    {
      label: "Resumes analyzed",
      value: stats.resumes.analyzed,
      hint: `${stats.resumes.total} total in your dossier`,
      progress: ratioPercent(stats.resumes.analyzed, stats.resumes.total),
      icon: FileCheck2,
      iconBg: "bg-teal-50 text-teal-700",
      barColor: "bg-teal-600",
    },
    {
      label: "Matches found",
      value: stats.matches.total,
      hint: `${stats.matches.relevant} relevant · ${stats.matches.high_relevance} high fit`,
      progress: ratioPercent(stats.matches.relevant, stats.matches.total),
      icon: Target,
      iconBg: "bg-teal-50 text-teal-700",
      barColor: "bg-teal-600",
    },
  ];

  const secondary = [
    {
      label: "Average score",
      value: stats.matches.average_score !== null ? `${stats.matches.average_score}%` : "—",
    },
    {
      label: "Top score",
      value: stats.matches.top_score !== null ? `${stats.matches.top_score}%` : "—",
    },
    {
      label: "Active runs",
      value: String(stats.discovery.active_runs),
    },
    {
      label: "Failed runs",
      value: String(stats.discovery.failed_runs),
    },
  ];

  const memberSince = formatDate(stats.member_since);

  return (
    <section aria-labelledby="stats-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="stats-heading" className="text-lg leading-tight font-semibold tracking-tight text-slate-900">
          Jobs, resumes, and matches
        </h2>
        {memberSince && (
          <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-xs font-medium text-slate-500">
            Member since {memberSince}
          </span>
        )}
      </div>

      {/* Primary KPI Strip */}
      <div className="flex flex-wrap gap-4 sm:grid sm:grid-cols-3">
        {primary.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.label}
              className="flex flex-col items-center justify-between gap-3 p-4 border-b border-slate-100"
            >
              <div className="flex items-center justify-between gap-2">
                <dt className="text-xs font-semibold text-slate-500">{item.label}</dt>
                <span
                  className={`flex h-9 w-9 items-center justify-center rounded-xl ${item.iconBg}`}
                >
                  <Icon size={17} aria-hidden="true" />
                </span>
              </div>

              <div className="mt-2 flex items-baseline justify-between gap-2">
                <dd className="text-3xl font-semibold tracking-tight text-slate-950 tabular-nums">
                  {item.value.toLocaleString()}
                </dd>
                {item.progress !== null && (
                  <span className="font-mono text-xs font-medium text-slate-500">
                    {item.progress}%
                  </span>
                )}
              </div>

              <div>
                {item.progress !== null && (
                  <div className="mb-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${item.barColor}`}
                      style={{ width: `${item.progress}%` }}
                    />
                  </div>
                )}
                <dd className="text-xs text-slate-500">{item.hint}</dd>
              </div>
            </div>
          );
        })}
      </div>

      {/* Secondary Telemetry Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 py-3 border-t border-slate-100 border-b border-slate-100">
        {secondary.map((item) => (
          <div key={item.label} className="flex items-center justify-between gap-2 px-3">
            <dt className="text-xs font-medium text-slate-500">{item.label}</dt>
            <dd className="font-mono text-sm font-semibold text-slate-900">
              <span>{item.value}</span>
            </dd>
          </div>
        ))}
      </div>
    </section>
  );
}
