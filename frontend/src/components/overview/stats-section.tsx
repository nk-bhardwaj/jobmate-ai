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

export function StatsSection({ stats }: { stats: UserStats }) {
  const primary = [
    {
      label: "Jobs discovered",
      value: stats.discovery.jobs_discovered,
      hint: `${stats.discovery.completed_runs} of ${stats.discovery.total_runs} runs completed`,
    },
    {
      label: "Resumes analyzed",
      value: stats.resumes.analyzed,
      hint: `${stats.resumes.total} total in your dossier`,
    },
    {
      label: "Matches found",
      value: stats.matches.total,
      hint: `${stats.matches.relevant} relevant · ${stats.matches.high_relevance} high fit`,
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
    { label: "Active runs", value: String(stats.discovery.active_runs) },
    { label: "Failed runs", value: String(stats.discovery.failed_runs) },
  ];

  const memberSince = formatDate(stats.member_since);

  return (
    <section aria-labelledby="stats-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="stats-heading" className="text-lg leading-tight font-semibold tracking-tight text-black">
          Jobs, resumes, and matches
        </h2>
        {memberSince && <span className="text-xs text-slate-500">Member since {memberSince}</span>}
      </div>

      <div className="grid border-y border-slate-100 sm:grid-cols-3 sm:divide-x sm:divide-slate-100">
        {primary.map((item) => (
          <div key={item.label} className="py-5 sm:px-6 sm:first:pl-0">
            <dt className="text-xs font-medium text-slate-800">{item.label}</dt>
            <dd className="mt-2 text-3xl font-semibold tracking-tight text-black tabular-nums">
              {item.value.toLocaleString()}
            </dd>
            <p className="mt-1 text-xs text-slate-800">{item.hint}</p>
          </div>
        ))}
      </div>

      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
        {secondary.map((item) => (
          <div key={item.label} className="flex items-baseline justify-between gap-2">
            <dt className="text-xs text-slate-800">{item.label}</dt>
            <dd className="font-mono text-sm font-medium text-black">{item.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
