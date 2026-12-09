-- Migration: 007_add_gmail_ingestion
-- Description: Gmail sync runs, processed-message tracking, and incremental
--              sync state on the existing Gmail connection.
-- Created: 2026-12-10

-- Incremental sync watermark and re-authorization signal. A revoked
-- connection keeps its row so the UI can show "reconnect required".
ALTER TABLE gmail_connections
    ADD COLUMN last_synced_at TIMESTAMPTZ,
    ADD COLUMN revoked_at TIMESTAMPTZ;

COMMENT ON COLUMN gmail_connections.last_synced_at IS 'Successful sync watermark used to narrow the next Gmail query';
COMMENT ON COLUMN gmail_connections.revoked_at IS 'Set when Google rejects the refresh token; cleared on reconnect';

-- One row per synchronization attempt. Lifecycle mirrors job_discovery_runs:
-- PENDING -> PROCESSING -> COMPLETED | FAILED (source of truth for recovery).
CREATE TABLE gmail_sync_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    messages_found INTEGER NOT NULL DEFAULT 0,
    messages_processed INTEGER NOT NULL DEFAULT 0,
    jobs_extracted INTEGER NOT NULL DEFAULT 0,
    jobs_stored INTEGER NOT NULL DEFAULT 0,
    matches_created INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_gmail_sync_runs_user_created ON gmail_sync_runs(user_id, created_at DESC);
CREATE INDEX idx_gmail_sync_runs_status ON gmail_sync_runs(status);

-- Message-level idempotency: an email is classified and extracted at most
-- once per user. Stores only metadata, never the email body.
CREATE TABLE gmail_processed_messages (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message_id TEXT NOT NULL,
    classification TEXT NOT NULL,
    jobs_extracted INTEGER NOT NULL DEFAULT 0,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, message_id)
);

COMMENT ON TABLE gmail_processed_messages IS 'Gmail message ids already classified for this user (dedup marker)';
