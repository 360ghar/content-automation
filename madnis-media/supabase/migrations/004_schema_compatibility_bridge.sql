-- Compatibility bridge for backend/domain naming alignment and incremental migration

-- ============================================================================
-- ENUM VALUE EXPANSION FOR BACKEND COMPATIBILITY
-- ============================================================================

ALTER TYPE project_status ADD VALUE IF NOT EXISTS 'active';
ALTER TYPE project_status ADD VALUE IF NOT EXISTS 'paused';
ALTER TYPE project_status ADD VALUE IF NOT EXISTS 'cancelled';
ALTER TYPE project_status ADD VALUE IF NOT EXISTS 'checkpoint';
ALTER TYPE project_status ADD VALUE IF NOT EXISTS 'archived';

ALTER TYPE message_role ADD VALUE IF NOT EXISTS 'assistant';

ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'running';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'paused';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'processing';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'completed';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'approved';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'rejected';
ALTER TYPE generation_status ADD VALUE IF NOT EXISTS 'regenerating';

ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'image';
ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'video';
ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'audio';
ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'script';
ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'thumbnail';
ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'character_ref';
ALTER TYPE asset_type ADD VALUE IF NOT EXISTS 'location_ref';

-- ============================================================================
-- PROJECT FIELD CANONICALIZATION (user_id/title -> owner_id/name)
-- ============================================================================

ALTER TABLE projects
  ADD COLUMN IF NOT EXISTS owner_id UUID REFERENCES users(id) ON DELETE CASCADE,
  ADD COLUMN IF NOT EXISTS name TEXT;

UPDATE projects
SET owner_id = COALESCE(owner_id, user_id)
WHERE owner_id IS NULL;

UPDATE projects
SET name = COALESCE(name, title)
WHERE name IS NULL;

CREATE INDEX IF NOT EXISTS idx_projects_owner_id ON projects(owner_id);
CREATE INDEX IF NOT EXISTS idx_projects_name ON projects(name);

CREATE OR REPLACE FUNCTION sync_project_compat_columns()
RETURNS TRIGGER AS $$
BEGIN
  NEW.user_id := COALESCE(NEW.user_id, NEW.owner_id);
  NEW.owner_id := COALESCE(NEW.owner_id, NEW.user_id);
  NEW.title := COALESCE(NEW.title, NEW.name);
  NEW.name := COALESCE(NEW.name, NEW.title);
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS sync_project_compat_columns_trigger ON projects;
CREATE TRIGGER sync_project_compat_columns_trigger
  BEFORE INSERT OR UPDATE ON projects
  FOR EACH ROW
  EXECUTE FUNCTION sync_project_compat_columns();

-- ============================================================================
-- CHAT TABLE COMPATIBILITY (chat_messages <-> conversation_messages)
-- ============================================================================

-- Note: The database uses 'ai' role, backend expects 'assistant'
-- This view provides the mapping for backwards compatibility

CREATE OR REPLACE VIEW conversation_messages AS
SELECT
  id,
  project_id,
  role,
  content,
  metadata,
  created_at
FROM chat_messages;

-- ============================================================================
-- COLUMN COMPATIBILITY FOR REPOSITORY ACCESS
-- ============================================================================

ALTER TABLE activity_log
  ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_activity_log_user_id ON activity_log(user_id);

ALTER TABLE exports
  ADD COLUMN IF NOT EXISTS category TEXT;

CREATE INDEX IF NOT EXISTS idx_exports_category ON exports(category);

-- ============================================================================
-- BILLING QUERY SUPPORT INDEXES
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_assets_project_id_metadata_file_size
  ON assets(project_id, ((metadata->>'file_size')));

CREATE INDEX IF NOT EXISTS idx_invoices_user_status_date
  ON invoices(user_id, status, invoice_date DESC);

CREATE INDEX IF NOT EXISTS idx_user_subscriptions_user_status_created
  ON user_subscriptions(user_id, status, created_at DESC);
