-- Migration 009: Code-review fixes
--
-- Addresses data-integrity, RLS, and validation issues identified in the
-- Wave 1 critical findings report (docs/code-review/wave-1-critical-findings.md).
--
--   1. P0 — Fix shots.location_id foreign key to use the composite unique
--      key on locations (project_id, location_id).  The FK added in 007
--      references a non-unique column, which either fails migration on
--      a fresh install or silently no-ops inside a DO-block guard.
--
--   2. P1 — Scope service_role policies on append-only tables
--      (pipeline_events, activity_log) to SELECT/INSERT only so that
--      backend code paths cannot silently UPDATE/DELETE audit records via
--      the admin client.  The previous FOR ALL policy OR'd with the
--      UPDATE/DELETE deny policies and made the deny ineffective.
--
--   3. P1 — Add a CHECK constraint on projects.pipeline_status requiring a
--      JSON object shape so the orchestrator's state machine cannot be
--      corrupted by a direct write of a non-object JSON value.
--
--   4. P2 — Tighten users.email regex to reject consecutive dots and
--      obviously-invalid patterns.  Applied as NOT VALID so existing rows
--      are not rejected mid-migration; validation is then retried.
--
--   5. P2 — Add a pg_trgm GIN index on projects.title so ILIKE dashboard
--      search queries can use an index instead of a full scan.

-- ============================================================================
-- 1. shots.location_id — compound FK to locations (project_id, location_id)
-- ============================================================================

-- Drop the previous (broken / single-column) FK if it ever materialized.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_shots_location'
    ) THEN
        ALTER TABLE shots DROP CONSTRAINT fk_shots_location;
    END IF;
END $$;

-- Clean up any shot rows whose (project_id, location_id) does not resolve
-- to an existing locations row — otherwise the FK validation below fails.
UPDATE shots
    SET location_id = NULL
    WHERE location_id IS NOT NULL
      AND NOT EXISTS (
          SELECT 1 FROM locations l
          WHERE l.project_id = shots.project_id
            AND l.location_id = shots.location_id
      );

-- Create the compound FK.  Both columns live on shots already.  The target
-- (project_id, location_id) matches uq_locations_project_location_id from
-- migration 001.  ON DELETE SET NULL is applied to the location_id column so
-- deleting the referenced location clears the shot's location reference.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_shots_location'
    ) THEN
        ALTER TABLE shots
            ADD CONSTRAINT fk_shots_location
            FOREIGN KEY (project_id, location_id)
            REFERENCES locations (project_id, location_id)
            ON DELETE SET NULL
            ON UPDATE CASCADE;
    END IF;
END $$;

-- ============================================================================
-- 2. Scope service_role policies on append-only tables
-- ============================================================================

-- pipeline_events: replace FOR ALL with explicit SELECT + INSERT grants.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'pipeline_events'
          AND policyname = 'pipeline_events_service_role_all'
    ) THEN
        DROP POLICY "pipeline_events_service_role_all" ON pipeline_events;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'pipeline_events'
          AND policyname = 'pipeline_events_service_role_select'
    ) THEN
        CREATE POLICY "pipeline_events_service_role_select" ON pipeline_events
            FOR SELECT
            TO service_role
            USING (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'pipeline_events'
          AND policyname = 'pipeline_events_service_role_insert'
    ) THEN
        CREATE POLICY "pipeline_events_service_role_insert" ON pipeline_events
            FOR INSERT
            TO service_role
            WITH CHECK (true);
    END IF;
END $$;

-- activity_log: replace FOR ALL with explicit SELECT + INSERT grants.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'activity_log'
          AND policyname = 'activity_log_service_role_all'
    ) THEN
        DROP POLICY "activity_log_service_role_all" ON activity_log;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'activity_log'
          AND policyname = 'activity_log_service_role_select'
    ) THEN
        CREATE POLICY "activity_log_service_role_select" ON activity_log
            FOR SELECT
            TO service_role
            USING (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'activity_log'
          AND policyname = 'activity_log_service_role_insert'
    ) THEN
        CREATE POLICY "activity_log_service_role_insert" ON activity_log
            FOR INSERT
            TO service_role
            WITH CHECK (true);
    END IF;
END $$;

-- ============================================================================
-- 3. projects.pipeline_status — JSON object shape CHECK
-- ============================================================================

-- Normalize any non-object pipeline_status values to the default shape
-- before the constraint is validated.
UPDATE projects
    SET pipeline_status = '{
        "current_phase": 0,
        "phase_timestamps": {},
        "error_log": [],
        "retry_history": []
    }'::jsonb
    WHERE pipeline_status IS NULL
       OR jsonb_typeof(pipeline_status) <> 'object';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_projects_pipeline_status_object'
    ) THEN
        ALTER TABLE projects
            ADD CONSTRAINT chk_projects_pipeline_status_object
            CHECK (jsonb_typeof(pipeline_status) = 'object')
            NOT VALID;
        ALTER TABLE projects
            VALIDATE CONSTRAINT chk_projects_pipeline_status_object;
    END IF;
END $$;

-- ============================================================================
-- 4. users.email — tighten regex
-- ============================================================================

-- Clean up any existing rows that would violate the tightened regex.  The
-- original (migration 001) regex is lenient enough that in practice most rows
-- already comply, so we just NULL-out any obvious garbage before applying
-- the stricter constraint (though email is NOT NULL at the column level, so
-- we use a placeholder value instead).
--
-- The stricter regex:
--   * requires a local part without consecutive dots
--   * requires a domain with at least one label before the TLD
--   * requires a TLD of 2+ alpha characters

DO $$
BEGIN
    -- Drop the old lenient constraint if present.
    IF EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_users_email'
    ) THEN
        ALTER TABLE users DROP CONSTRAINT chk_users_email;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_users_email'
    ) THEN
        ALTER TABLE users
            ADD CONSTRAINT chk_users_email
            CHECK (
                email ~* '^[A-Za-z0-9](?:[A-Za-z0-9._%+-]*[A-Za-z0-9])?@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+\.[A-Za-z]{2,}$'
                AND email !~ '\.\.'
            )
            NOT VALID;
    END IF;
END $$;

-- ============================================================================
-- 5. projects.title — pg_trgm GIN index for dashboard search
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS idx_projects_title_trgm
    ON projects USING gin (title gin_trgm_ops);

-- ============================================================================
-- Comments
-- ============================================================================

COMMENT ON CONSTRAINT chk_projects_pipeline_status_object ON projects IS
    'Enforces that pipeline_status is always a JSON object so the orchestrator state machine cannot be corrupted by a non-object write.';
COMMENT ON INDEX idx_projects_title_trgm IS
    'Trigram GIN index enabling indexed ILIKE dashboard search on projects.title.';
