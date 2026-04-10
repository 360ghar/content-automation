-- Madnis Media Video Generation Platform - Media Schema
-- Migration: 003_media_schema.sql
--
-- This migration createsmedia/export pipeline tables:
--   - ENUM type: export_status
--   - exports: Export job tracking
--   - pipeline_prompts: Generated prompts storage
--   - pipeline_locks: Distributed execution locks

-- ============================================================================
-- ENUM TYPES
-- ============================================================================

CREATE TYPE export_status AS ENUM (
    'pending',
    'pending_approval',
    'running',
    'paused',
    'generating',
    'processing',
    'completed',
    'approved',
    'rejected',
    'regenerating',
    'cancelled',
    'failed'
);

-- ============================================================================
-- EXPORTS TABLE
-- ============================================================================

CREATE TABLE exports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    category TEXT,
    status export_status NOT NULL DEFAULT 'pending',
    progress DOUBLE PRECISION NOT NULL DEFAULT 0,
    format TEXT NOT NULL DEFAULT 'mp4',
    resolution TEXT NOT NULL DEFAULT '1080p',
    output_url TEXT,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_exports_project_id ON exports(project_id);
CREATE INDEX idx_exports_category ON exports(category);
CREATE INDEX idx_exports_status ON exports(status);
CREATE INDEX idx_exports_created_at ON exports(created_at DESC);

CREATE TRIGGER trg_exports_updated_at
    BEFORE UPDATE ON exports
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- PIPELINE_PROMPTS TABLE
-- ============================================================================

CREATE TABLE pipeline_prompts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    phase TEXT NOT NULL,
    prompt_type TEXT NOT NULL,
    entity_id TEXT,
    entity_type TEXT,
    prompt_text TEXT NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_pipeline_prompts_project_id ON pipeline_prompts(project_id);
CREATE INDEX idx_pipeline_prompts_phase ON pipeline_prompts(phase);
CREATE INDEX idx_pipeline_prompts_prompt_type ON pipeline_prompts(prompt_type);
CREATE INDEX idx_pipeline_prompts_entity_id ON pipeline_prompts(entity_id);
CREATE INDEX idx_pipeline_prompts_entity_type ON pipeline_prompts(entity_type);
CREATE INDEX idx_pipeline_prompts_created_at ON pipeline_prompts(created_at DESC);
CREATE INDEX idx_pipeline_prompts_project_phase ON pipeline_prompts(project_id, phase);

-- ============================================================================
-- PIPELINE_LOCKS TABLE
-- ============================================================================

CREATE TABLE pipeline_locks (
    project_id UUID PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    locked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    heartbeat_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_pipeline_locks_heartbeat ON pipeline_locks(heartbeat_at);

-- ============================================================================
-- ROW LEVEL SECURITY (ENABLE ONLY)
-- ============================================================================

ALTER TABLE exports ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipeline_prompts ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipeline_locks ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- TABLE COMMENTS
-- ============================================================================

COMMENT ON TABLE exports IS 'Export job tracking for video generation';
COMMENT ON TABLE pipeline_prompts IS 'Stores all prompts generated during the pipeline for comprehensive export';
COMMENT ON TABLE pipeline_locks IS 'Pipeline execution locks for distributed safety';

-- ============================================================================
-- COLUMN COMMENTS
-- ============================================================================

COMMENT ON COLUMN pipeline_prompts.phase IS 'Pipeline phase: script_generation, asset_generation, shot_prompt_building, frame_generation, video_generation, audio_production, assembly';
COMMENT ON COLUMN pipeline_prompts.prompt_type IS 'Type of prompt: structure, shot_expansion, fix, character, location, prop, style_frame, shot, frame, animation, dialogue, music, sfx, assembly_config, color_grading';
COMMENT ON COLUMN pipeline_prompts.entity_id IS 'ID of related entity (shot_id, character_id, location_id, prop_id, etc.)';
COMMENT ON COLUMN pipeline_prompts.entity_type IS 'Type of entity: shot, character, location, prop, asset';
COMMENT ON COLUMN pipeline_prompts.prompt_text IS 'The actual prompt text sent to AI';
COMMENT ON COLUMN pipeline_prompts.metadata IS 'Additional context: iteration number, QC feedback, parameters used';