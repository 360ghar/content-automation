-- Migration: 009_security_and_contract_hardening.sql
-- Purpose:
-- 1) Apply security hardening for routines/storage/asset policies
-- 2) Align schema contracts (projects.description, exports.status typing)

-- ============================================================================
-- CONTRACT ALIGNMENT
-- ============================================================================

ALTER TABLE projects
  ADD COLUMN IF NOT EXISTS description TEXT;

DO $$
DECLARE
  required_statuses TEXT[] := ARRAY[
    'pending',
    'pending_approval',
    'running',
    'paused',
    'generating',
    'processing',
    'complete',
    'completed',
    'approved',
    'rejected',
    'regenerating',
    'cancelled',
    'failed'
  ];
  status_value TEXT;
  enum_labels TEXT[] := ARRAY[]::TEXT[];
  create_type_sql TEXT;
BEGIN
  FOREACH status_value IN ARRAY required_statuses LOOP
    IF NOT (status_value = ANY(enum_labels)) THEN
      enum_labels := array_append(enum_labels, status_value);
    END IF;
  END LOOP;

  FOR status_value IN
    SELECT DISTINCT lower(status)
    FROM exports
    WHERE status IS NOT NULL AND btrim(status) <> ''
    ORDER BY lower(status)
  LOOP
    IF NOT (status_value = ANY(enum_labels)) THEN
      enum_labels := array_append(enum_labels, status_value);
    END IF;
  END LOOP;

  IF EXISTS (
    SELECT 1
    FROM pg_type export_type
    JOIN pg_namespace export_namespace
      ON export_namespace.oid = export_type.typnamespace
    WHERE export_type.typname = 'export_status'
      AND export_namespace.nspname = 'public'
  ) THEN
    EXECUTE 'DROP TYPE public.export_status';
  END IF;

  SELECT format(
    'CREATE TYPE public.export_status AS ENUM (%s)',
    string_agg(quote_literal(label), ', ' ORDER BY ordinality)
  )
  INTO create_type_sql
  FROM unnest(enum_labels) WITH ORDINALITY AS labels(label, ordinality);

  EXECUTE create_type_sql;
END
$$;

ALTER TABLE exports
  ALTER COLUMN status DROP DEFAULT;

ALTER TABLE exports
  ALTER COLUMN status TYPE export_status
  USING (
    CASE
      WHEN status IS NULL OR btrim(status) = '' THEN 'pending'::export_status
      ELSE lower(status)::export_status
    END
  );

ALTER TABLE exports
  ALTER COLUMN status SET DEFAULT 'pending'::export_status;

-- ============================================================================
-- SECURITY HARDENING (ROUTINES)
-- ============================================================================

REVOKE EXECUTE ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON ALL ROUTINES IN SCHEMA public TO service_role;

-- ============================================================================
-- SECURITY HARDENING (ASSETS RLS)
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
-- SECURITY HARDENING (STORAGE OBJECT POLICIES)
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

UPDATE storage.buckets
SET public = false
WHERE id = 'assets';

-- ============================================================================
-- SECURITY HARDENING (COMPATIBILITY VIEW GRANTS)
-- ============================================================================

DO $$
BEGIN
  IF to_regclass('public.conversation_messages') IS NOT NULL THEN
    EXECUTE 'REVOKE ALL ON TABLE public.conversation_messages FROM PUBLIC, anon, authenticated';
    EXECUTE 'GRANT SELECT ON TABLE public.conversation_messages TO service_role';
  END IF;
END
$$;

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
