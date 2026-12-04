-- Migration: 003_create_resumes_storage_bucket
-- Description: Create the private "resumes" Storage bucket for resume uploads
-- Created: 2026-12-04
--
-- NOTE: Run this against Supabase via the SQL Editor or psql as the
-- `postgres`/`supabase_admin` role. The bucket is created as PRIVATE.
-- The backend uses the service_role key, which bypasses RLS, so uploads
-- work without object-level policies. The policies below are optional and
-- only needed if clients access Storage directly with the anon key.

-- 1. Create the private "resumes" bucket (idempotent)
INSERT INTO storage.buckets (id, name, public)
VALUES ('resumes', 'resumes', false)
ON CONFLICT (id) DO NOTHING;

-- 2. (Optional) Object-level policies for direct client access.
--    Skip these if only the backend (service_role) touches Storage.
--
-- Allow authenticated users to read their own objects:
-- CREATE POLICY "resumes_select_own" ON storage.objects
--     FOR SELECT USING (
--         bucket_id = 'resumes'
--         AND (storage.foldername(name))[1] = auth.uid()::text
--     );
--
-- Allow authenticated users to upload to their own folder:
-- CREATE POLICY "resumes_insert_own" ON storage.objects
--     FOR INSERT WITH CHECK (
--         bucket_id = 'resumes'
--         AND (storage.foldername(name))[1] = auth.uid()::text
--     );
--
-- Allow authenticated users to delete their own objects:
-- CREATE POLICY "resumes_delete_own" ON storage.objects
--     FOR DELETE USING (
--         bucket_id = 'resumes'
--         AND (storage.foldername(name))[1] = auth.uid()::text
--     );