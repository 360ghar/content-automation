-- Migration: 011_audit_and_function_hardening.sql
-- Purpose:
-- 1) Remove client-write paths to backend-managed audit tables in already-migrated DBs
-- 2) Pin search_path on existing SECURITY DEFINER functions created by older migrations

-- ============================================================================
-- AUDIT/LOG TABLE PRIVILEGE HARDENING
-- ============================================================================

REVOKE INSERT, UPDATE, DELETE
  ON TABLE pipeline_events, activity_log, generation_attempts, reference_usages,
           pipeline_audit_log, prompt_versions, asset_relationships
  FROM PUBLIC, anon, authenticated;

GRANT SELECT
  ON TABLE pipeline_events, activity_log, generation_attempts, reference_usages,
           pipeline_audit_log, prompt_versions, asset_relationships
  TO authenticated;

GRANT ALL
  ON TABLE pipeline_events, activity_log, generation_attempts, reference_usages,
           pipeline_audit_log, prompt_versions, asset_relationships
  TO service_role;

-- ============================================================================
-- AUDIT/LOG RLS HARDENING
-- ============================================================================

DROP POLICY IF EXISTS "Users can create pipeline events in own projects" ON pipeline_events;
DROP POLICY IF EXISTS "Users can create activity logs in own projects" ON activity_log;
DROP POLICY IF EXISTS "Users can create generation attempts in own projects" ON generation_attempts;
DROP POLICY IF EXISTS "Users can create reference usages in own projects" ON reference_usages;
DROP POLICY IF EXISTS "Users can create audit logs in own projects" ON pipeline_audit_log;
DROP POLICY IF EXISTS "Users can create prompt versions in own projects" ON prompt_versions;
DROP POLICY IF EXISTS "Users can create asset relationships in own projects" ON asset_relationships;

-- ============================================================================
-- SECURITY DEFINER SEARCH PATH HARDENING
-- ============================================================================

DO $$
DECLARE
  function_signatures TEXT[] := ARRAY[
    'public.get_project_stats(uuid)',
    'public.log_activity(uuid,text,public.activity_category,text,jsonb)',
    'public.log_pipeline_event(uuid,text,integer,jsonb)',
    'public.handle_new_user()',
    'public.get_user_subscription(uuid)',
    'public.get_user_usage_stats(uuid)',
    'public.get_generation_stats(uuid)',
    'public.log_generation_attempt(uuid,uuid,text,integer,text,text,jsonb,text,text)',
    'public.log_pipeline_audit(uuid,integer,text,text,jsonb,jsonb,double precision,text)'
  ];
  function_signature TEXT;
  function_identifier REGPROCEDURE;
BEGIN
  FOREACH function_signature IN ARRAY function_signatures LOOP
    function_identifier := to_regprocedure(function_signature);

    IF function_identifier IS NOT NULL THEN
      EXECUTE format(
        'ALTER FUNCTION %s SET search_path = public, pg_temp',
        function_identifier
      );
    END IF;
  END LOOP;
END
$$;
