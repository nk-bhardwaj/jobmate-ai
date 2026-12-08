import Link from "next/link";

export interface RecommendedJob {
  id: string;
  title: string;
  company: string | null;
  location: string | null;
  match: { relevance_score: number };
}

export function RecommendedSection({ jobs }: { jobs: RecommendedJob[] }) {
  if (jobs.length === 0) return null;

  return (
    <section>
      <div className="flex items-baseline justify-between">
        <h2 className="section-heading">Recommended opportunities</h2>
        <Link href="/recommended-jobs" className="text-sm font-medium text-primary hover:underline">
          View all
        </Link>
      </div>
      <ul className="mt-4 divide-y divide-border border-y border-border">
        {jobs.map((job) => (
          <li key={job.id} className="flex items-center justify-between gap-6 py-4">
            <div className="min-w-0">
              <p className="truncate font-medium text-foreground">{job.title}</p>
              <p className="mt-0.5 truncate text-sm text-muted">
                {[job.company, job.location].filter(Boolean).join(" · ") || "—"}
              </p>
            </div>
            <div className="w-28 shrink-0">
              <div className="flex items-baseline justify-between font-mono text-[10px] uppercase tracking-wider text-muted">
                <span>Match</span>
                <span className="text-foreground">{job.match.relevance_score}%</span>
              </div>
              <div className="mt-1.5 h-0.5 bg-border">
                <div
                  className="h-full bg-primary"
                  style={{ width: `${job.match.relevance_score}%` }}
                />
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
