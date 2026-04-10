-- Migration 010: Add missing indexes for critical query paths
-- These indexes improve performance for common queries in the assets and shots tables

-- Composite index for filtering assets by project and status (common in pipeline queries)
CREATE INDEX IF NOT EXISTS idx_assets_project_status 
ON assets(project_id, status);

-- Composite index for assets by project and asset_type (used in asset listing)
CREATE INDEX IF NOT EXISTS idx_assets_project_type 
ON assets(project_id, asset_type);

-- Index for shots by project and scene (common in shot queries)
CREATE INDEX IF NOT EXISTS idx_shots_project_scene 
ON shots(project_id, scene_id);

-- Index for conversation messages by project and role (used in chat history)
CREATE INDEX IF NOT EXISTS idx_conversation_messages_project_role 
ON conversation_messages(project_id, role);

-- Index for pipeline_audit_log by project and phase (used in pipeline tracking)
CREATE INDEX IF NOT EXISTS idx_pipeline_audit_log_project_phase 
ON pipeline_audit_log(project_id, phase);

-- Index for exports by project and status (used in export tracking)
CREATE INDEX IF NOT EXISTS idx_exports_project_status 
ON exports(project_id, status);

-- Add comment explaining the purpose of these indexes
COMMENT ON INDEX idx_assets_project_status IS 'Optimizes queries filtering assets by project and status';
COMMENT ON INDEX idx_assets_project_type IS 'Optimizes queries filtering assets by project and type';
COMMENT ON INDEX idx_shots_project_scene IS 'Optimizes queries filtering shots by project and scene';
COMMENT ON INDEX idx_conversation_messages_project_role IS 'Optimizes chat history queries by project and message role';
COMMENT ON INDEX idx_pipeline_audit_log_project_phase IS 'Optimizes pipeline tracking queries by project and phase';
COMMENT ON INDEX idx_exports_project_status IS 'Optimizes export tracking queries by project and status';
