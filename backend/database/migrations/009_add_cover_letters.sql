-- Migration: 009_add_cover_letters
-- Description: One editable cover letter per application, generated from the
--              user's resume and the job, then freely edited by the user.
-- Created: 2026-12-11

CREATE TABLE cover_letters (
    application_id UUID PRIMARY KEY REFERENCES applications(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    generated_at TIMESTAMPTZ,
    edited_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
