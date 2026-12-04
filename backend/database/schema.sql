-- Users table
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Resumes table
CREATE TABLE resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size BIGINT NOT NULL,
    description TEXT,
    parse_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (parse_status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    parsed_data JSONB,
    parse_error TEXT,
    parsed_at TIMESTAMPTZ,
    parse_started_at TIMESTAMPTZ,
    parse_attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index for finding resumes by user
CREATE INDEX idx_resumes_user_id ON resumes(user_id);

-- Index for finding resumes by user and creation date
CREATE INDEX idx_resumes_user_created ON resumes(user_id, created_at DESC);

-- Index for parsing recovery/worker polling
CREATE INDEX idx_resumes_parse_status ON resumes(parse_status);
