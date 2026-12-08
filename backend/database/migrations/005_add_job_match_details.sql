-- Persist the structured parts of the AI match evaluation so the API can
-- return them without re-running the AI. Existing rows keep empty arrays.
ALTER TABLE job_matches
    ADD COLUMN matching_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN missing_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN experience_assessment TEXT;

COMMENT ON COLUMN job_matches.matching_skills IS 'Skills evidenced in the resume and relevant to the job';
COMMENT ON COLUMN job_matches.missing_skills IS 'Job requirements the resume does not evidence';
COMMENT ON COLUMN job_matches.experience_assessment IS 'AI assessment of experience/seniority fit';
