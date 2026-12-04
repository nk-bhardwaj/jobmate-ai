-- Migration: 003_add_resume_parsing
-- Description: Add parsing status and structured parsed data to resumes
-- Created: 2026-12-05
--
-- Status lifecycle: PENDING -> PROCESSING -> COMPLETED | FAILED
-- Jobs are persisted in the database so they can be retried and recovered
-- after an application restart.

ALTER TABLE resumes
    ADD COLUMN IF NOT EXISTS parse_status TEXT NOT NULL DEFAULT 'PENDING',
    ADD COLUMN IF NOT EXISTS parsed_data JSONB,
    ADD COLUMN IF NOT EXISTS parse_error TEXT,
    ADD COLUMN IF NOT EXISTS parsed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS parse_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS parse_attempts INTEGER NOT NULL DEFAULT 0;

-- Keep the status constrained to the supported lifecycle values.
ALTER TABLE resumes
    DROP CONSTRAINT IF EXISTS resumes_parse_status_check;

ALTER TABLE resumes
    ADD CONSTRAINT resumes_parse_status_check
    CHECK (parse_status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED'));

-- Supports startup recovery and worker polling.
CREATE INDEX IF NOT EXISTS idx_resumes_parse_status ON resumes(parse_status);

COMMENT ON COLUMN resumes.parse_status IS 'Resume parsing lifecycle status';
COMMENT ON COLUMN resumes.parsed_data IS 'Validated structured resume data (JSONB)';
COMMENT ON COLUMN resumes.parse_error IS 'Last parsing error, if any';
COMMENT ON COLUMN resumes.parsed_at IS 'Timestamp when parsing last completed successfully';
COMMENT ON COLUMN resumes.parse_started_at IS 'Timestamp when the current parsing attempt started';
COMMENT ON COLUMN resumes.parse_attempts IS 'Number of parsing attempts made';
