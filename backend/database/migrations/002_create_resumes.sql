-- Migration: 002_create_resumes
-- Description: Create resumes table for resume management
-- Created: 2026-12-04

-- Resumes table
CREATE TABLE resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size BIGINT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index for finding resumes by user
CREATE INDEX idx_resumes_user_id ON resumes(user_id);

-- Index for finding resumes by user and creation date
CREATE INDEX idx_resumes_user_created ON resumes(user_id, created_at DESC);

-- Trigger to auto-update updated_at on resumes table
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_resumes_updated_at
    BEFORE UPDATE ON resumes
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Comments for documentation
COMMENT ON TABLE resumes IS 'User resume files and metadata';
COMMENT ON COLUMN resumes.id IS 'Unique identifier (UUID)';
COMMENT ON COLUMN resumes.user_id IS 'Reference to users table (cascade on delete)';
COMMENT ON COLUMN resumes.file_name IS 'Original uploaded filename';
COMMENT ON COLUMN resumes.storage_path IS 'Private Supabase Storage path';
COMMENT ON COLUMN resumes.file_type IS 'Uploaded file MIME type';
COMMENT ON COLUMN resumes.file_size IS 'File size in bytes';
COMMENT ON COLUMN resumes.description IS 'Optional user-provided resume description';
COMMENT ON COLUMN resumes.created_at IS 'Timestamp when resume was uploaded';
COMMENT ON COLUMN resumes.updated_at IS 'Timestamp when resume metadata was last updated';