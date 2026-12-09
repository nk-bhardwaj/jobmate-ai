-- Migration: 006_add_gmail_connections
-- Description: Per-user Gmail OAuth connection. Stores only the encrypted
--              refresh token; one connection per user (reconnect updates it).
-- Created: 2026-12-09

CREATE TABLE gmail_connections (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    encrypted_refresh_token TEXT NOT NULL,
    scope TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE gmail_connections IS 'Gmail OAuth connections; refresh tokens are encrypted at rest';
COMMENT ON COLUMN gmail_connections.encrypted_refresh_token IS 'Fernet-encrypted Google refresh token; never returned by the API';
COMMENT ON COLUMN gmail_connections.scope IS 'Granted OAuth scopes reported by Google';
