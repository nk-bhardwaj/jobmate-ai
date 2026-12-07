-- Migration: 004_add_job_discovery
-- Description: Create job discovery tables (jobs, job_discovery_runs, job_matches)
-- Created: 2026-12-07
--
-- `jobs` stores normalized job listings shared across all users.
-- `job_discovery_runs` tracks each user's discovery execution.
-- `job_matches` connects users to jobs and stores personalized AI results.
--
-- Discovery run lifecycle: PENDING -> PROCESSING -> COMPLETED | FAILED
-- The status column is the source of truth so runs can be retried and
-- recovered after an application restart (same pattern as resume parsing).

-- Jobs table (shared across users)
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT,
    location TEXT,
    description TEXT,
    employment_type TEXT NOT NULL DEFAULT 'other'
        CHECK (employment_type IN ('full_time', 'part_time', 'contract',
                                   'internship', 'temporary', 'apprenticeship', 'other')),
    salary_min NUMERIC(12, 2),
    salary_max NUMERIC(12, 2),
    currency TEXT,
    salary_period TEXT
        CHECK (salary_period IS NULL
               OR salary_period IN ('year', 'month', 'week', 'day', 'hour')),
    application_url TEXT NOT NULL,
    posted_at TIMESTAMPTZ,
    raw JSONB NOT NULL DEFAULT '{}'::jsonb,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- One row per provider listing. Upserts use ON CONFLICT (provider, external_id).
    CONSTRAINT jobs_provider_external_id_key UNIQUE (provider, external_id)
);

-- Recent jobs for feeds and new-job detection
CREATE INDEX idx_jobs_created_at ON jobs(created_at DESC);

-- Job discovery runs (per user)
CREATE TABLE job_discovery_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id UUID REFERENCES resumes(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    queries JSONB,
    jobs_found INTEGER NOT NULL DEFAULT 0,
    matches_created INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_job_discovery_runs_user_created ON job_discovery_runs(user_id, created_at DESC);

-- Supports startup recovery and worker polling (mirrors idx_resumes_parse_status)
CREATE INDEX idx_job_discovery_runs_status ON job_discovery_runs(status);

-- Job matches (user-specific)
CREATE TABLE job_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    resume_id UUID REFERENCES resumes(id) ON DELETE SET NULL,
    relevance_score NUMERIC(5, 4) NOT NULL
        CHECK (relevance_score >= 0 AND relevance_score <= 1),
    relevance_summary TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- One current match per user per job; re-evaluation updates the same row.
    CONSTRAINT job_matches_user_job_key UNIQUE (user_id, job_id)
);

-- Personalized job feed, best matches first
CREATE INDEX idx_job_matches_user_score ON job_matches(user_id, relevance_score DESC);

-- Keep updated_at current for the new tables (same function as resumes).
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS update_jobs_updated_at ON jobs;
CREATE TRIGGER update_jobs_updated_at
    BEFORE UPDATE ON jobs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_job_discovery_runs_updated_at ON job_discovery_runs;
CREATE TRIGGER update_job_discovery_runs_updated_at
    BEFORE UPDATE ON job_discovery_runs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_job_matches_updated_at ON job_matches;
CREATE TRIGGER update_job_matches_updated_at
    BEFORE UPDATE ON job_matches
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Comments for documentation
COMMENT ON TABLE jobs IS 'Normalized job listings shared across all users';
COMMENT ON COLUMN jobs.provider IS 'Provider identifier (e.g. himalayas, jobicy, remotive, arbeitnow)';
COMMENT ON COLUMN jobs.external_id IS 'Provider job ID or canonical job URL';
COMMENT ON COLUMN jobs.raw IS 'Original provider payload, kept for debugging and future improvements';
COMMENT ON COLUMN jobs.first_seen_at IS 'When this job was first ingested';
COMMENT ON COLUMN jobs.last_seen_at IS 'Last time this job was confirmed listed by the provider';
COMMENT ON TABLE job_discovery_runs IS 'Per-user job discovery execution status and results';
COMMENT ON COLUMN job_discovery_runs.queries IS 'AI-generated search queries used for this run';
COMMENT ON COLUMN job_discovery_runs.jobs_found IS 'Number of jobs fetched into the shared jobs table';
COMMENT ON COLUMN job_discovery_runs.matches_created IS 'Number of user-specific matches written';
COMMENT ON TABLE job_matches IS 'User-specific AI relevance results for shared jobs';
COMMENT ON COLUMN job_matches.relevance_score IS 'AI relevance of the job for this user, 0..1';
COMMENT ON COLUMN job_matches.relevance_summary IS 'Short AI explanation of the relevance score';
