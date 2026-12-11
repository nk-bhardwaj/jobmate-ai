export interface ApplicationStats {
  total: number;
  saved: number;
  applied: number;
  interview: number;
  rejected: number;
  offer: number;
}

export interface Stats {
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

export type UserStats = Stats & { applications: ApplicationStats };
