-- Madnis Media Video Generation Platform - Initial Schema
-- Migration: 001_initial_schema.sql

-- ============================================================================
-- ENUM TYPES
-- ============================================================================

CREATE TYPE project_status AS ENUM (
  'draft',
  'active',
  'ideation',
  'script_generation',
  'asset_generation',
  'video_generation',
  'audio_production',
  'assembly',
  'paused',
  'cancelled',
  'checkpoint',
  'completed',
  'archived',
  'failed'
);

CREATE TYPE message_role AS ENUM (
  'user',
  'ai',
  'assistant',
  'system'
);

CREATE TYPE location_category AS ENUM (
  'interior',
  'exterior',
  'hybrid'
);

CREATE TYPE shot_type AS ENUM (
  'establishing_wide',
  'medium_shot',
  'close_up',
  'extreme_close_up',
  'over_the_shoulder',
  'pov',
  'reaction',
  'insert',
  'aerial',
  'cutaway'
);

CREATE TYPE generation_status AS ENUM (
  'pending',
  'running',
  'paused',
  'generating',
  'processing',
  'complete',
  'completed',
  'approved',
  'rejected',
  'regenerating',
  'failed'
);

CREATE TYPE asset_type AS ENUM (
  'image',
  'video',
  'audio',
  'script',
  'thumbnail',
  'style_frame',
  'character_reference',
  'character_ref',
  'location_background',
  'location_ref',
  'prop_reference',
  'start_frame',
  'video_clip',
  'audio_dialogue',
  'audio_music',
  'audio_sfx'
);

CREATE TYPE activity_category AS ENUM (
  'asset',
  'shot',
  'audio',
  'pipeline',
  'qc'
);

-- ============================================================================
-- EXTENSIONS
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- USERS TABLE (Profile extending Supabase auth.users)
-- ============================================================================

CREATE TABLE users (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  full_name TEXT,
  avatar_url TEXT,
  preferences JSONB DEFAULT '{
    "aspect_ratio": "16:9",
    "frame_rate": 24,
    "language": "en-US",
    "notifications": true
  }'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  CONSTRAINT valid_email CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_created_at ON users(created_at DESC);

-- ============================================================================
-- PROJECTS TABLE
-- ============================================================================

CREATE TABLE projects (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  status project_status DEFAULT 'draft',
  current_phase INTEGER DEFAULT 0,
  idea_document JSONB DEFAULT '{}'::jsonb,
  creative_brief JSONB DEFAULT '{}'::jsonb,
  master_script JSONB DEFAULT '{}'::jsonb,
  user_preferences JSONB DEFAULT '{
    "aspect_ratio": "16:9",
    "frame_rate": 24,
    "primary_language": "en-US",
    "subtitle_language": null,
    "target_resolution": "1080p",
    "output_format": "mp4",
    "color_grading_intensity": "medium",
    "transition_style": "cut"
  }'::jsonb,
  pipeline_status JSONB DEFAULT '{
    "current_phase": 0,
    "phase_timestamps": {},
    "error_log": [],
    "retry_history": []
  }'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_projects_user_id ON projects(user_id);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_projects_created_at ON projects(created_at DESC);
CREATE INDEX idx_projects_current_phase ON projects(current_phase);

-- ============================================================================
-- CHAT_MESSAGES TABLE
-- ============================================================================

CREATE TABLE chat_messages (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  role message_role NOT NULL,
  content TEXT NOT NULL,
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_messages_project_id ON chat_messages(project_id);
CREATE INDEX idx_chat_messages_created_at ON chat_messages(created_at DESC);
CREATE INDEX idx_chat_messages_role ON chat_messages(role);

-- ============================================================================
-- CHARACTERS TABLE
-- ============================================================================

CREATE TABLE characters (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  character_id TEXT NOT NULL,
  name TEXT NOT NULL,
  role TEXT,
  demographics JSONB DEFAULT '{}'::jsonb,
  facial_features JSONB DEFAULT '{}'::jsonb,
  hair JSONB DEFAULT '{}'::jsonb,
  default_costume JSONB DEFAULT '{}'::jsonb,
  costume_variations JSONB DEFAULT '[]'::jsonb,
  voice_profile JSONB DEFAULT '{}'::jsonb,
  personality_traits JSONB DEFAULT '{}'::jsonb,
  arc_summary TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  CONSTRAINT unique_character_id_per_project UNIQUE (project_id, character_id)
);

CREATE INDEX idx_characters_project_id ON characters(project_id);
CREATE INDEX idx_characters_character_id ON characters(character_id);
CREATE INDEX idx_characters_name ON characters(name);

-- ============================================================================
-- LOCATIONS TABLE
-- ============================================================================

CREATE TABLE locations (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  location_id TEXT NOT NULL,
  name TEXT NOT NULL,
  category location_category DEFAULT 'interior',
  default_time_of_day TEXT DEFAULT 'day',
  default_weather TEXT DEFAULT 'clear',
  ambient_mood TEXT,
  key_visual_elements JSONB DEFAULT '[]'::jsonb,
  lighting_notes JSONB DEFAULT '{}'::jsonb,
  sound_ambience JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  CONSTRAINT unique_location_id_per_project UNIQUE (project_id, location_id)
);

CREATE INDEX idx_locations_project_id ON locations(project_id);
CREATE INDEX idx_locations_location_id ON locations(location_id);
CREATE INDEX idx_locations_category ON locations(category);

-- ============================================================================
-- PROPS TABLE
-- ============================================================================

CREATE TABLE props (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  prop_id TEXT NOT NULL,
  name TEXT NOT NULL,
  description TEXT,
  narrative_significance TEXT,
  associated_characters TEXT[] DEFAULT '{}',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  CONSTRAINT unique_prop_id_per_project UNIQUE (project_id, prop_id)
);

CREATE INDEX idx_props_project_id ON props(project_id);
CREATE INDEX idx_props_prop_id ON props(prop_id);
CREATE INDEX idx_props_name ON props(name);

-- ============================================================================
-- SHOTS TABLE
-- ============================================================================

CREATE TABLE shots (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  shot_id TEXT NOT NULL,
  shot_type shot_type DEFAULT 'medium_shot',
  duration_seconds FLOAT DEFAULT 4.0,
  camera_movement TEXT DEFAULT 'static',
  characters_present JSONB DEFAULT '[]'::jsonb,
  location_id TEXT,
  props_present TEXT[] DEFAULT '{}',
  action_description TEXT,
  dialogue JSONB DEFAULT '[]'::jsonb,
  emotional_beat TEXT,
  generation_strategy JSONB DEFAULT '{}'::jsonb,
  continuity_notes TEXT,
  transition_out TEXT DEFAULT 'cut',
  sfx_cues JSONB DEFAULT '[]'::jsonb,
  status generation_status DEFAULT 'pending',
  order_index INTEGER DEFAULT 0,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  CONSTRAINT unique_shot_id_per_project UNIQUE (project_id, shot_id),
  CONSTRAINT valid_duration CHECK (duration_seconds > 0 AND duration_seconds <= 60)
);

CREATE INDEX idx_shots_project_id ON shots(project_id);
CREATE INDEX idx_shots_shot_id ON shots(shot_id);
CREATE INDEX idx_shots_status ON shots(status);
CREATE INDEX idx_shots_order_index ON shots(order_index);
CREATE INDEX idx_shots_location_id ON shots(location_id);

-- ============================================================================
-- ASSETS TABLE
-- ============================================================================

CREATE TABLE assets (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  asset_id TEXT NOT NULL,
  asset_type asset_type NOT NULL,
  file_path TEXT NOT NULL,
  generation_prompt TEXT,
  quality_score INTEGER DEFAULT 0,
  approved BOOLEAN DEFAULT FALSE,
  retry_count INTEGER DEFAULT 0,
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  
  CONSTRAINT unique_asset_id_per_project UNIQUE (project_id, asset_id),
  CONSTRAINT valid_quality_score CHECK (quality_score >= 0 AND quality_score <= 100),
  CONSTRAINT valid_retry_count CHECK (retry_count >= 0)
);

CREATE INDEX idx_assets_project_id ON assets(project_id);
CREATE INDEX idx_assets_asset_id ON assets(asset_id);
CREATE INDEX idx_assets_asset_type ON assets(asset_type);
CREATE INDEX idx_assets_approved ON assets(approved);
CREATE INDEX idx_assets_quality_score ON assets(quality_score);

-- ============================================================================
-- PIPELINE_EVENTS TABLE
-- ============================================================================

CREATE TABLE pipeline_events (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  phase INTEGER DEFAULT 0,
  payload JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_pipeline_events_project_id ON pipeline_events(project_id);
CREATE INDEX idx_pipeline_events_event_type ON pipeline_events(event_type);
CREATE INDEX idx_pipeline_events_phase ON pipeline_events(phase);
CREATE INDEX idx_pipeline_events_created_at ON pipeline_events(created_at DESC);

-- ============================================================================
-- ACTIVITY_LOG TABLE
-- ============================================================================

CREATE TABLE activity_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  event_type TEXT NOT NULL,
  category activity_category NOT NULL,
  message TEXT NOT NULL,
  details JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_activity_log_project_id ON activity_log(project_id);
CREATE INDEX idx_activity_log_user_id ON activity_log(user_id);
CREATE INDEX idx_activity_log_event_type ON activity_log(event_type);
CREATE INDEX idx_activity_log_category ON activity_log(category);
CREATE INDEX idx_activity_log_created_at ON activity_log(created_at DESC);

-- ============================================================================
-- TRIGGERS FOR updated_at TIMESTAMPS
-- ============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_users_updated_at
  BEFORE UPDATE ON users
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_projects_updated_at
  BEFORE UPDATE ON projects
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_characters_updated_at
  BEFORE UPDATE ON characters
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_locations_updated_at
  BEFORE UPDATE ON locations
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_props_updated_at
  BEFORE UPDATE ON props
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_shots_updated_at
  BEFORE UPDATE ON shots
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_assets_updated_at
  BEFORE UPDATE ON assets
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ============================================================================

-- Enable RLS on all tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE characters ENABLE ROW LEVEL SECURITY;
ALTER TABLE locations ENABLE ROW LEVEL SECURITY;
ALTER TABLE props ENABLE ROW LEVEL SECURITY;
ALTER TABLE shots ENABLE ROW LEVEL SECURITY;
ALTER TABLE assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipeline_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE activity_log ENABLE ROW LEVEL SECURITY;

-- Users policies
CREATE POLICY "Users can view own profile"
  ON users FOR SELECT
  USING (auth.uid() = id);

CREATE POLICY "Users can update own profile"
  ON users FOR UPDATE
  USING (auth.uid() = id);

CREATE POLICY "Users can insert own profile"
  ON users FOR INSERT
  WITH CHECK (auth.uid() = id);

-- Projects policies
CREATE POLICY "Users can view own projects"
  ON projects FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "Users can create own projects"
  ON projects FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own projects"
  ON projects FOR UPDATE
  USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own projects"
  ON projects FOR DELETE
  USING (auth.uid() = user_id);

-- Chat messages policies
CREATE POLICY "Users can view own project messages"
  ON chat_messages FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = chat_messages.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create messages in own projects"
  ON chat_messages FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = chat_messages.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Characters policies
CREATE POLICY "Users can view own project characters"
  ON characters FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = characters.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create characters in own projects"
  ON characters FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = characters.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own project characters"
  ON characters FOR UPDATE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = characters.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can delete own project characters"
  ON characters FOR DELETE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = characters.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Locations policies
CREATE POLICY "Users can view own project locations"
  ON locations FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = locations.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create locations in own projects"
  ON locations FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = locations.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own project locations"
  ON locations FOR UPDATE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = locations.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can delete own project locations"
  ON locations FOR DELETE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = locations.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Props policies
CREATE POLICY "Users can view own project props"
  ON props FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = props.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create props in own projects"
  ON props FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = props.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own project props"
  ON props FOR UPDATE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = props.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can delete own project props"
  ON props FOR DELETE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = props.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Shots policies
CREATE POLICY "Users can view own project shots"
  ON shots FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = shots.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create shots in own projects"
  ON shots FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = shots.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own project shots"
  ON shots FOR UPDATE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = shots.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can delete own project shots"
  ON shots FOR DELETE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = shots.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Assets policies
CREATE POLICY "Users can view own project assets"
  ON assets FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = assets.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create assets in own projects"
  ON assets FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = assets.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own project assets"
  ON assets FOR UPDATE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = assets.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can delete own project assets"
  ON assets FOR DELETE
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = assets.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Pipeline events policies
CREATE POLICY "Users can view own project pipeline events"
  ON pipeline_events FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = pipeline_events.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create pipeline events in own projects"
  ON pipeline_events FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = pipeline_events.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- Activity log policies
CREATE POLICY "Users can view own project activity logs"
  ON activity_log FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = activity_log.project_id
      AND projects.user_id = auth.uid()
    )
  );

CREATE POLICY "Users can create activity logs in own projects"
  ON activity_log FOR INSERT
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM projects
      WHERE projects.id = activity_log.project_id
      AND projects.user_id = auth.uid()
    )
  );

-- ============================================================================
-- HELPER FUNCTIONS
-- ============================================================================

CREATE OR REPLACE FUNCTION get_project_stats(project_uuid UUID)
RETURNS JSONB AS $$
DECLARE
  result JSONB;
BEGIN
  SELECT jsonb_build_object(
    'total_shots', (SELECT COUNT(*) FROM shots WHERE project_id = project_uuid),
    'completed_shots', (SELECT COUNT(*) FROM shots WHERE project_id = project_uuid AND status = 'complete'),
    'pending_shots', (SELECT COUNT(*) FROM shots WHERE project_id = project_uuid AND status = 'pending'),
    'failed_shots', (SELECT COUNT(*) FROM shots WHERE project_id = project_uuid AND status = 'failed'),
    'total_assets', (SELECT COUNT(*) FROM assets WHERE project_id = project_uuid),
    'approved_assets', (SELECT COUNT(*) FROM assets WHERE project_id = project_uuid AND approved = true),
    'total_characters', (SELECT COUNT(*) FROM characters WHERE project_id = project_uuid),
    'total_locations', (SELECT COUNT(*) FROM locations WHERE project_id = project_uuid),
    'avg_quality_score', (SELECT AVG(quality_score) FROM assets WHERE project_id = project_uuid)
  ) INTO result;
  
  RETURN result;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION log_activity(
  p_project_id UUID,
  p_event_type TEXT,
  p_category activity_category,
  p_message TEXT,
  p_details JSONB DEFAULT '{}'::jsonb
)
RETURNS UUID AS $$
DECLARE
  log_id UUID;
BEGIN
  INSERT INTO activity_log (project_id, event_type, category, message, details)
  VALUES (p_project_id, p_event_type, p_category, p_message, p_details)
  RETURNING id INTO log_id;
  
  RETURN log_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION log_pipeline_event(
  p_project_id UUID,
  p_event_type TEXT,
  p_phase INTEGER,
  p_payload JSONB DEFAULT '{}'::jsonb
)
RETURNS UUID AS $$
DECLARE
  event_id UUID;
BEGIN
  INSERT INTO pipeline_events (project_id, event_type, phase, payload)
  VALUES (p_project_id, p_event_type, p_phase, p_payload)
  RETURNING id INTO event_id;
  
  RETURN event_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- ============================================================================
-- TRIGGER FOR AUTO-CREATING USER PROFILE
-- ============================================================================

CREATE OR REPLACE FUNCTION handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO public.users (id, email, full_name, avatar_url)
  VALUES (
    NEW.id,
    NEW.email,
    COALESCE(NEW.raw_user_meta_data->>'full_name', NEW.email),
    NEW.raw_user_meta_data->>'avatar_url'
  );
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW
  EXECUTE FUNCTION handle_new_user();

-- ============================================================================
-- COMMENTS FOR DOCUMENTATION
-- ============================================================================

COMMENT ON TABLE users IS 'User profiles extending Supabase auth.users';
COMMENT ON TABLE projects IS 'Video generation projects with pipeline state';
COMMENT ON TABLE chat_messages IS 'Chat history for ideation phase conversations';
COMMENT ON TABLE characters IS 'Character definitions with visual and voice profiles';
COMMENT ON TABLE locations IS 'Location definitions with visual and audio properties';
COMMENT ON TABLE props IS 'Prop definitions with narrative significance';
COMMENT ON TABLE shots IS 'Individual shot definitions with generation parameters';
COMMENT ON TABLE assets IS 'Generated assets (images, videos, audio) with QC metadata';
COMMENT ON TABLE pipeline_events IS 'Event log for pipeline state changes';
COMMENT ON TABLE activity_log IS 'Chronological activity log for dashboard display';

COMMENT ON TYPE project_status IS 'Project lifecycle status across all phases';
COMMENT ON TYPE message_role IS 'Chat message sender role';
COMMENT ON TYPE location_category IS 'Location type classification';
COMMENT ON TYPE shot_type IS 'Camera shot type taxonomy';
COMMENT ON TYPE generation_status IS 'Asset/shot generation status';
COMMENT ON TYPE asset_type IS 'Asset type classification';
COMMENT ON TYPE activity_category IS 'Activity log event category';
