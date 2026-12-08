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
      hint: `${stats.resumes.total} in your dossier`,
    },
    {
      label: "Matches found",
      value: stats.matches.total,
      hint: `${stats.matches.relevant} relevant`,
    },
  ];

  const secondary = [
    { label: "Average score", value: stats.matches.average_score },
    { label: "Top score", value: stats.matches.top_score },
    { label: "Active runs", value: stats.discovery.active_runs },
    { label: "Failed runs", value: stats.discovery.failed_runs },
  ];

  const memberSince = formatDate(stats.member_since);

  return (
    <section>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="section-heading">At a glance</h2>
        {memberSince && <p className="text-xs text-muted">Member since {memberSince}</p>}
      </div>

      <dl className="mt-5 grid gap-6 sm:grid-cols-3">
        {primary.map((item) => (
          <div key={item.label} className="border-t border-border pt-4">
            <dt className="eyebrow text-muted">{item.label}</dt>
            <dd className="mt-2 font-editorial text-4xl leading-none text-foreground">
              {item.value}
            </dd>
            <dd className="mt-2 text-xs text-muted">{item.hint}</dd>
          </div>
        ))}
      </dl>

      <dl className="mt-8 grid grid-cols-2 gap-x-6 gap-y-4 border-t border-border pt-5 sm:grid-cols-4">
        {secondary.map((item) => (
          <div key={item.label}>
            <dt className="eyebrow text-muted">{item.label}</dt>
            <dd className="mt-1 font-mono text-lg text-foreground">{item.value ?? "—"}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
