-- Migration: 010_security_runtime_followups.sql
-- Purpose:
-- 1) Enforce routine/view grant hardening in already-migrated environments
-- 2) Finalize asset/storage write/read policy hardening
-- 3) Align generation_status enum with runtime/API contracts

-- ============================================================================
-- ROUTINE EXECUTION HARDENING
-- ============================================================================

REVOKE EXECUTE ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON ALL ROUTINES IN SCHEMA public TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
REVOKE EXECUTE ON ROUTINES FROM PUBLIC, anon, authenticated;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
GRANT EXECUTE ON ROUTINES TO service_role;

-- ============================================================================
-- COMPATIBILITY VIEW GRANT HARDENING
-- ============================================================================

DO $$
BEGIN
  IF to_regclass('public.conversation_messages') IS NOT NULL THEN
    BEGIN
      EXECUTE 'ALTER VIEW public.conversation_messages SET (security_invoker = true)';
    EXCEPTION
      WHEN OTHERS THEN
        NULL;
    END;
    EXECUTE 'REVOKE ALL ON TABLE public.conversation_messages FROM PUBLIC, anon, authenticated';
    EXECUTE 'GRANT SELECT ON TABLE public.conversation_messages TO service_role';
  END IF;
END
$$;

-- ============================================================================
-- ASSETS RLS HARDENING
-- ============================================================================

DROP POLICY IF EXISTS "Users can create assets in own projects" ON assets;
DROP POLICY IF EXISTS "Users can update own project assets" ON assets;
DROP POLICY IF EXISTS "Users can delete own project assets" ON assets;

DROP POLICY IF EXISTS "Service role can manage all assets" ON assets;
CREATE POLICY "Service role can manage all assets"
  ON assets FOR ALL
  USING ((auth.jwt() ->> 'role') = 'service_role')
  WITH CHECK ((auth.jwt() ->> 'role') = 'service_role');

-- ============================================================================
-- STORAGE OBJECT POLICY HARDENING
-- ============================================================================

DROP POLICY IF EXISTS "Public read access for assets bucket" ON storage.objects;
DROP POLICY IF EXISTS "Users can read own project files" ON storage.objects;
CREATE POLICY "Users can read own project files"
  ON storage.objects FOR SELECT
  USING (
    bucket_id = 'assets'
    AND auth.role() = 'authenticated'
    AND EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can upload to own project folders" ON storage.objects;
CREATE POLICY "Users can upload to own project folders"
  ON storage.objects FOR INSERT
  WITH CHECK (
    bucket_id = 'assets'
    AND auth.role() = 'authenticated'
    AND EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can update own uploads" ON storage.objects;
CREATE POLICY "Users can update own uploads"
  ON storage.objects FOR UPDATE
  USING (
    bucket_id = 'assets'
    AND auth.role() = 'authenticated'
    AND EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
      AND projects.user_id = auth.uid()
    )
  )
  WITH CHECK (
    bucket_id = 'assets'
    AND auth.role() = 'authenticated'
    AND EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can delete own uploads" ON storage.objects;
CREATE POLICY "Users can delete own uploads"
  ON storage.objects FOR DELETE
  USING (
    bucket_id = 'assets'
    AND auth.role() = 'authenticated'
    AND EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id::text = split_part(storage.objects.name, '/', 1)
      AND projects.user_id = auth.uid()
    )
  );

UPDATE storage.buckets
SET public = false
WHERE id = 'assets';

-- ============================================================================
-- ENUM CONTRACT ALIGNMENT
-- ============================================================================

ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'pending_approval';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'cancelled';
