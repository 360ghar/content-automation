-- Migration: 007_export_enhancement.sql
-- Description: Add columns and tables for comprehensive export of all pipeline data
-- This ensures all intermediate prompts, QC history, and generation parameters are persisted

-- ============================================================================
-- ADD COLUMNS TO SHOTS TABLE
-- ============================================================================

-- Add prompt columns to shots for each generation phase
ALTER TABLE shots ADD COLUMN IF NOT EXISTS shot_prompt TEXT;
COMMENT ON COLUMN shots.shot_prompt IS 'Complete prompt built for shot generation (Phase 4)';

ALTER TABLE shots ADD COLUMN IF NOT EXISTS frame_generation_prompt TEXT;
COMMENT ON COLUMN shots.frame_generation_prompt IS 'Prompt used to generate the start frame image (Phase 5)';

ALTER TABLE shots ADD COLUMN IF NOT EXISTS animation_prompt TEXT;
COMMENT ON COLUMN shots.animation_prompt IS 'Prompt used to animate start frame into video (Phase 6)';

-- Add asset linkage columns
ALTER TABLE shots ADD COLUMN IF NOT EXISTS start_frame_id UUID REFERENCES assets(id) ON DELETE SET NULL;
COMMENT ON COLUMN shots.start_frame_id IS 'Reference to the start frame asset';

ALTER TABLE shots ADD COLUMN IF NOT EXISTS video_clip_id UUID REFERENCES assets(id) ON DELETE SET NULL;
COMMENT ON COLUMN shots.video_clip_id IS 'Reference to the generated video clip asset';

-- Create indexes for asset lookups
CREATE INDEX IF NOT EXISTS idx_shots_start_frame_id ON shots(start_frame_id);
CREATE INDEX IF NOT EXISTS idx_shots_video_clip_id ON shots(video_clip_id);

-- ============================================================================
-- ADD COLUMNS TO ASSETS TABLE
-- ============================================================================

-- Add QC history column to store all QC iterations (not just final)
ALTER TABLE assets ADD COLUMN IF NOT EXISTS qc_history JSONB DEFAULT '[]'::jsonb;
COMMENT ON COLUMN assets.qc_history IS 'Array of QC evaluations: [{iteration, score, issues, suggestions, passed}]';

-- Add full generation prompt (the complete prompt with all details)
ALTER TABLE assets ADD COLUMN IF NOT EXISTS full_generation_prompt TEXT;
COMMENT ON COLUMN assets.full_generation_prompt IS 'Complete generation prompt with all character/location/prop details';

-- ============================================================================
-- CREATE PIPELINE_PROMPTS TABLE
-- ============================================================================

-- Store all prompts generated during the pipeline for export
CREATE TABLE IF NOT EXISTS pipeline_prompts (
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

COMMENT ON TABLE pipeline_prompts IS 'Stores all prompts generated during the pipeline for comprehensive export';

COMMENT ON COLUMN pipeline_prompts.phase IS 'Pipeline phase: script_generation, asset_generation, shot_prompt_building, frame_generation, video_generation, audio_production, assembly';
COMMENT ON COLUMN pipeline_prompts.prompt_type IS 'Type of prompt: structure, shot_expansion, fix, character, location, prop, style_frame, shot, frame, animation, dialogue, music, sfx, assembly_config, color_grading';
COMMENT ON COLUMN pipeline_prompts.entity_id IS 'ID of related entity (shot_id, character_id, location_id, prop_id, etc.)';
COMMENT ON COLUMN pipeline_prompts.entity_type IS 'Type of entity: shot, character, location, prop, asset';
COMMENT ON COLUMN pipeline_prompts.prompt_text IS 'The actual prompt text sent to AI';
COMMENT ON COLUMN pipeline_prompts.metadata IS 'Additional context: iteration number, QC feedback, parameters used';

-- Create indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_pipeline_prompts_project_id ON pipeline_prompts(project_id);
CREATE INDEX IF NOT EXISTS idx_pipeline_prompts_phase ON pipeline_prompts(phase);
CREATE INDEX IF NOT EXISTS idx_pipeline_prompts_prompt_type ON pipeline_prompts(prompt_type);
CREATE INDEX IF NOT EXISTS idx_pipeline_prompts_entity_id ON pipeline_prompts(entity_id);
CREATE INDEX IF NOT EXISTS idx_pipeline_prompts_entity_type ON pipeline_prompts(entity_type);
CREATE INDEX IF NOT EXISTS idx_pipeline_prompts_created_at ON pipeline_prompts(created_at DESC);

-- ============================================================================
-- RLS POLICIES FOR PIPELINE_PROMPTS
-- ============================================================================

ALTER TABLE pipeline_prompts ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own project pipeline prompts" ON pipeline_prompts;
CREATE POLICY "Users can view own project pipeline prompts"
    ON pipeline_prompts FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_prompts.project_id
            AND projects.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Users can create pipeline prompts in own projects" ON pipeline_prompts;
CREATE POLICY "Users can create pipeline prompts in own projects"
    ON pipeline_prompts FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM projects
            WHERE projects.id = pipeline_prompts.project_id
            AND projects.user_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Service role can manage all pipeline prompts" ON pipeline_prompts;
CREATE POLICY "Service role can manage all pipeline prompts"
    ON pipeline_prompts FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- ============================================================================
-- TRIGGER FOR UPDATED_AT
-- ============================================================================

-- No updated_at needed for pipeline_prompts (append-only table)
