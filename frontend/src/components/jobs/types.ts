export interface JobMatch {
  job_id: string;
  relevance_score: number;
  explanation: string | null;
  matching_skills: string[];
  missing_skills: string[];
  experience_assessment: string | null;
  resume_id: string | null;
  matched_at: string | null;
}

export interface JobDetail {
  id: string;
  provider: string;
  external_id: string | null;
  title: string;
  company: string | null;
  location: string | null;
  description: string | null;
  employment_type: string;
  salary_min: number | null;
  salary_max: number | null;
  currency: string | null;
  salary_period: string | null;
  application_url: string;
  posted_at: string | null;
  match: JobMatch;
}

export interface RecommendedJob {
  id: string;
  provider: string;
  title: string;
  company: string | null;
  location: string | null;
  description: string | null;
  employment_type: string;
  salary_min: number | null;
  salary_max: number | null;
  currency: string | null;
  salary_period: string | null;
  application_url: string;
  posted_at: string | null;
  match: JobMatch;
}

export interface DiscoveryRun {
  id: string;
  resume_id: string | null;
  status: string;
  jobs_found: number;
  matches_created: number;
  error: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface DiscoveryStats {
  jobs_discovered: number;
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  active_runs: number;
  last_run_at: string | null;
}
