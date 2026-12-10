-- Migration: 008_add_applications
-- Description: Per-user application tracking for saved jobs: status, applied
--              date, notes, and the application URL the user submitted.
-- Created: 2026-12-10

CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'SAVED'
        CHECK (status IN ('SAVED', 'APPLIED', 'INTERVIEW', 'REJECTED', 'OFFER')),
    applied_at DATE,
    notes TEXT,
    application_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT applications_user_job_key UNIQUE (user_id, job_id)
);

CREATE INDEX idx_applications_user_status ON applications(user_id, status, updated_at DESC);
