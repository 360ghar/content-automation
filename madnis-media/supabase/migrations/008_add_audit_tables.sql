-- Madnis Media Video Generation Platform - Audit Tables
-- Migration: 008_add_audit_tables.sql
-- Adds tables for comprehensive generation audit tracking

-- ============================================================================
-- GENERATION ATTEMPTS TABLE
-- ============================================================================
-- Tracks every generation attempt including retries, with full metadata

CREATE TABLE IF NOT EXISTS generation_attempts (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  asset_id UUID REFERENCES assets(id) ON DELETE SET NULL,
  shot_id TEXT,
  attempt_number INTEGER NOT NULL DEFAULT 1,
  status generation_status NOT NULL,
  prompt_text TEXT,
  negative_prompt TEXT,
  full_prompt TEXT,
  generation_params JSONB DEFAULT '{}'::jsonb,
  provider TEXT,
  model TEXT,
  seed BIGINT,
  inference_time_ms INTEGER,
  error_message TEXT,
  qc_score INTEGER,
  qc_issues JSONB DEFAULT '[]'::jsonb,
  qc_suggestions JSONB DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT valid_attempt_number CHECK (attempt_number > 0),
  CONSTRAINT valid_qc_score CHECK (qc_score IS NULL OR (qc_score >= 0 AND qc_score <= 100))
);

CREATE INDEX IF NOT EXISTS idx_generation_attempts_project ON generation_attempts(project_id);
CREATE INDEX IF NOT EXISTS idx_generation_attempts_asset ON generation_attempts(asset_id);
CREATE INDEX IF NOT EXISTS idx_generation_attempts_shot ON generation_attempts(shot_id);
CREATE INDEX IF NOT EXISTS idx_generation_attempts_created_at ON generation_attempts(created_at DESC);

COMMENT ON TABLE generation_attempts IS 'Tracks every generation attempt including retries and failures';
COMMENT ON COLUMN generation_attempts.prompt_text IS 'The positive/prompt used for generation';
COMMENT ON COLUMN generation_attempts.negative_prompt IS 'The negative prompt used';
COMMENT ON COLUMN generation_attempts.full_prompt IS 'Complete compiled prompt with all context';
COMMENT ON COLUMN generation_attempts.generation_params IS 'JSON containing all generation parameters (width, height, steps, cfg_scale, etc.)';
COMMENT ON COLUMN generation_attempts.inference_time_ms IS 'Time taken for AI inference in milliseconds';

-- ============================================================================
-- REFERENCE USAGES TABLE
-- ============================================================================
-- Tracks which reference images were used for each generation and their influence

CREATE TABLE IF NOT EXISTS reference_usages (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_asset_id UUID REFERENCES assets(id) ON DELETE CASCADE,
  target_asset_id UUID REFERENCES assets(id) ON DELETE CASCADE,
  target_shot_id TEXT,
  reference_type TEXT NOT NULL,  -- 'style', 'character', 'location', 'composition', 'continuity'
  influence_weight FLOAT DEFAULT 1.0,
  usage_context JSONB DEFAULT '{}'::jsonb,  -- Additional context about how reference was used
  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT valid_reference_type CHECK (reference_type IN ('style', 'character', 'location', 'composition', 'continuity', 'face', 'pose')),
  CONSTRAINT valid_influence_weight CHECK (influence_weight >= 0.0 AND influence_weight <= 2.0)
);

CREATE INDEX IF NOT EXISTS idx_reference_usages_project ON reference_usages(project_id);
CREATE INDEX IF NOT EXISTS idx_reference_usages_target_asset ON reference_usages(target_asset_id);
CREATE INDEX IF NOT EXISTS idx_reference_usages_target_shot ON reference_usages(target_shot_id);
CREATE INDEX IF NOT EXISTS idx_reference_usages_source ON reference_usages(source_asset_id);
CREATE INDEX IF NOT EXISTS idx_reference_usages_type ON reference_usages(reference_type);

COMMENT ON TABLE reference_usages IS 'Tracks reference image usage for each generation';
COMMENT ON COLUMN reference_usages.influence_weight IS 'Weight of influence (0.0-2.0, where 1.0 is standard)';
COMMENT ON COLUMN reference_usages.usage_context IS 'Additional context like face position, style strength, etc.';

-- ============================================================================
-- PIPELINE AUDIT LOG TABLE
-- ============================================================================
-- Comprehensive audit log of all pipeline activities

CREATE TABLE IF NOT EXISTS pipeline_audit_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  phase INTEGER NOT NULL,
  action TEXT NOT NULL,  -- 'started', 'completed', 'failed', 'checkpoint', 'paused', 'resumed'
  phase_name TEXT,
  inputs JSONB DEFAULT '{}'::jsonb,
  outputs JSONB DEFAULT '{}'::jsonb,
  duration_seconds FLOAT,
  error_message TEXT,
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT valid_phase CHECK (phase >= 0 AND phase <= 7),
  CONSTRAINT valid_action CHECK (action IN ('started', 'completed', 'failed', 'checkpoint', 'paused', 'resumed', 'cancelled', 'retry'))
);

CREATE INDEX IF NOT EXISTS idx_pipeline_audit_log_project ON pipeline_audit_log(project_id);
CREATE INDEX IF NOT EXISTS idx_pipeline_audit_log_phase ON pipeline_audit_log(phase);
CREATE INDEX IF NOT EXISTS idx_pipeline_audit_log_action ON pipeline_audit_log(action);
CREATE INDEX IF NOT EXISTS idx_pipeline_audit_log_created_at ON pipeline_audit_log(created_at DESC);

COMMENT ON TABLE pipeline_audit_log IS 'Comprehensive audit log of all pipeline phase activities';

-- ============================================================================
-- PROMPT VERSIONS TABLE
-- ============================================================================
-- Tracks prompt evolution through edits and regenerations

CREATE TABLE IF NOT EXISTS prompt_versions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  prompt_id TEXT NOT NULL,  -- shot_id or asset_type identifier
  version_number INTEGER NOT NULL DEFAULT 1,
  prompt_text TEXT NOT NULL,
  negative_prompt TEXT,
  generation_params JSONB DEFAULT '{}'::jsonb,
  references_used JSONB DEFAULT '[]'::jsonb,  -- Array of asset IDs used as references
  change_reason TEXT,  -- Why this version was created (edit, regenerate, etc.)
  user_feedback TEXT,  -- User feedback that triggered regeneration
  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT valid_version_number CHECK (version_number > 0)
);

CREATE INDEX IF NOT EXISTS idx_prompt_versions_project ON prompt_versions(project_id);
CREATE INDEX IF NOT EXISTS idx_prompt_versions_prompt_id ON prompt_versions(prompt_id);
CREATE INDEX IF NOT EXISTS idx_prompt_versions_version ON prompt_versions(version_number);
CREATE INDEX IF NOT EXISTS idx_prompt_versions_created_at ON prompt_versions(created_at DESC);

COMMENT ON TABLE prompt_versions IS 'Tracks prompt evolution and versioning';

-- ============================================================================
-- ASSET RELATIONSHIPS TABLE
-- ============================================================================
-- Tracks relationships between assets (e.g., frame -> video, character -> shot)

CREATE TABLE IF NOT EXISTS asset_relationships (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_asset_id UUID REFERENCES assets(id) ON DELETE CASCADE,
  target_asset_id UUID REFERENCES assets(id) ON DELETE CASCADE,
  relationship_type TEXT NOT NULL,  -- 'frame_to_video', 'character_ref', 'location_ref', 'audio_sync', etc.
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT valid_relationship_type CHECK (
    relationship_type IN (
      'frame_to_video',
      'character_reference',
      'location_reference',
      'style_reference',
      'audio_dialogue',
      'audio_music',
      'audio_sfx',
      'prop_reference'
    )
  )
);

CREATE INDEX IF NOT EXISTS idx_asset_relationships_project ON asset_relationships(project_id);
CREATE INDEX IF NOT EXISTS idx_asset_relationships_source ON asset_relationships(source_asset_id);
CREATE INDEX IF NOT EXISTS idx_asset_relationships_target ON asset_relationships(target_asset_id);
CREATE INDEX IF NOT EXISTS idx_asset_relationships_type ON asset_relationships(relationship_type);

COMMENT ON TABLE asset_relationships IS 'Tracks relationships and dependencies between generated assets';

-- ============================================================================
-- ROW LEVEL SECURITY POLICIES
-- ============================================================================

ALTER TABLE generation_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE reference_usages ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipeline_audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE prompt_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE asset_relationships ENABLE ROW LEVEL SECURITY;

REVOKE INSERT, UPDATE, DELETE
  ON TABLE generation_attempts, reference_usages, pipeline_audit_log, prompt_versions,
           asset_relationships
  FROM PUBLIC, anon, authenticated;
GRANT SELECT
  ON TABLE generation_attempts, reference_usages, pipeline_audit_log, prompt_versions,
           asset_relationships
  TO authenticated;
GRANT ALL
  ON TABLE generation_attempts, reference_usages, pipeline_audit_log, prompt_versions,
           asset_relationships
  TO service_role;

-- Generation attempts policies
DROP POLICY IF EXISTS "Users can view own project generation attempts" ON generation_attempts;
CREATE POLICY "Users can view own project generation attempts"
  ON generation_attempts FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = generation_attempts.project_id
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can create generation attempts in own projects" ON generation_attempts;

-- Reference usages policies
DROP POLICY IF EXISTS "Users can view own project reference usages" ON reference_usages;
CREATE POLICY "Users can view own project reference usages"
  ON reference_usages FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = reference_usages.project_id
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can create reference usages in own projects" ON reference_usages;

-- Pipeline audit log policies
DROP POLICY IF EXISTS "Users can view own project audit logs" ON pipeline_audit_log;
CREATE POLICY "Users can view own project audit logs"
  ON pipeline_audit_log FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = pipeline_audit_log.project_id
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can create audit logs in own projects" ON pipeline_audit_log;

-- Prompt versions policies
DROP POLICY IF EXISTS "Users can view own project prompt versions" ON prompt_versions;
CREATE POLICY "Users can view own project prompt versions"
  ON prompt_versions FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = prompt_versions.project_id
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can create prompt versions in own projects" ON prompt_versions;

-- Asset relationships policies
DROP POLICY IF EXISTS "Users can view own project asset relationships" ON asset_relationships;
CREATE POLICY "Users can view own project asset relationships"
  ON asset_relationships FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = asset_relationships.project_id
      AND projects.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can create asset relationships in own projects" ON asset_relationships;

-- ============================================================================
-- HELPER FUNCTIONS
-- ============================================================================

-- Function to get generation statistics for a project
CREATE OR REPLACE FUNCTION get_generation_stats(project_uuid UUID)
RETURNS JSONB AS $$
DECLARE
  result JSONB;
BEGIN
  SELECT jsonb_build_object(
    'total_attempts', (SELECT COUNT(*) FROM generation_attempts WHERE project_id = project_uuid),
    'successful_attempts', (SELECT COUNT(*) FROM generation_attempts WHERE project_id = project_uuid AND status IN ('complete', 'completed', 'approved')),
    'failed_attempts', (SELECT COUNT(*) FROM generation_attempts WHERE project_id = project_uuid AND status = 'failed'),
    'retry_attempts', (SELECT COUNT(*) FROM generation_attempts WHERE project_id = project_uuid AND attempt_number > 1),
    'avg_inference_time_ms', (SELECT AVG(inference_time_ms) FROM generation_attempts WHERE project_id = project_uuid AND inference_time_ms IS NOT NULL),
    'avg_qc_score', (SELECT AVG(qc_score) FROM generation_attempts WHERE project_id = project_uuid AND qc_score IS NOT NULL),
    'total_references_used', (SELECT COUNT(*) FROM reference_usages WHERE project_id = project_uuid)
  ) INTO result;

  RETURN result;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp;

-- Function to log a generation attempt
CREATE OR REPLACE FUNCTION log_generation_attempt(
  p_project_id UUID,
  p_asset_id UUID DEFAULT NULL,
  p_shot_id TEXT DEFAULT NULL,
  p_attempt_number INTEGER DEFAULT 1,
  p_status TEXT DEFAULT 'pending',
  p_prompt_text TEXT DEFAULT NULL,
  p_generation_params JSONB DEFAULT '{}'::jsonb,
  p_provider TEXT DEFAULT NULL,
  p_model TEXT DEFAULT NULL
)
RETURNS UUID AS $$
DECLARE
  attempt_id UUID;
BEGIN
  INSERT INTO generation_attempts (
    project_id, asset_id, shot_id, attempt_number, status,
    prompt_text, generation_params, provider, model
  ) VALUES (
    p_project_id, p_asset_id, p_shot_id, p_attempt_number, p_status::generation_status,
    p_prompt_text, p_generation_params, p_provider, p_model
  )
  RETURNING id INTO attempt_id;

  RETURN attempt_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp;

-- Function to log pipeline audit entry
CREATE OR REPLACE FUNCTION log_pipeline_audit(
  p_project_id UUID,
  p_phase INTEGER,
  p_action TEXT,
  p_phase_name TEXT DEFAULT NULL,
  p_inputs JSONB DEFAULT '{}'::jsonb,
  p_outputs JSONB DEFAULT '{}'::jsonb,
  p_duration_seconds FLOAT DEFAULT NULL,
  p_error_message TEXT DEFAULT NULL
)
RETURNS UUID AS $$
DECLARE
  audit_id UUID;
BEGIN
  INSERT INTO pipeline_audit_log (
    project_id, phase, action, phase_name, inputs, outputs,
    duration_seconds, error_message
  ) VALUES (
    p_project_id, p_phase, p_action, p_phase_name, p_inputs, p_outputs,
    p_duration_seconds, p_error_message
  )
  RETURNING id INTO audit_id;

  RETURN audit_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp;

-- ============================================================================
-- COMMENTS FOR DOCUMENTATION
-- ============================================================================

COMMENT ON FUNCTION get_generation_stats IS 'Returns generation statistics for a project';
COMMENT ON FUNCTION log_generation_attempt IS 'Logs a new generation attempt';
COMMENT ON FUNCTION log_pipeline_audit IS 'Logs a pipeline audit entry';
