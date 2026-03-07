export interface Project {
  id: string
  name: string
  description: string | null
  status: ProjectStatus
  created_at: string
  updated_at: string
}

export enum ProjectStatus {
  DRAFT = 'draft',
  ACTIVE = 'active',
  IDEATION = 'ideation',
  SCRIPT_GENERATION = 'script_generation',
  ASSET_GENERATION = 'asset_generation',
  VIDEO_GENERATION = 'video_generation',
  AUDIO_PRODUCTION = 'audio_production',
  ASSEMBLY = 'assembly',
  PAUSED = 'paused',
  CANCELLED = 'cancelled',
  CHECKPOINT = 'checkpoint',
  COMPLETED = 'completed',
  ARCHIVED = 'archived',
  FAILED = 'failed',
}

export interface Pipeline {
  id: string
  project_id: string
  status: PipelineStatus
  current_phase: PipelinePhaseState
  created_at: string
  updated_at: string
}

export enum PipelineStatus {
  PENDING = 'pending',
  RUNNING = 'running',
  PAUSED = 'paused',
  CHECKPOINT = 'checkpoint',
  STAGE_COMPLETE = 'stage_complete',
  SCOPE_REACHED = 'scope_reached',
  CANCELLED = 'cancelled',
  COMPLETED = 'completed',
  FAILED = 'failed',
}

export enum PipelinePhase {
  IDEATION = 'ideation',
  SCRIPT_GENERATION = 'script_generation',
  ASSET_GENERATION = 'asset_generation',
  SHOT_PROMPT_BUILDING = 'shot_prompt_building',
  FRAME_GENERATION = 'frame_generation',
  VIDEO_GENERATION = 'video_generation',
  AUDIO_PRODUCTION = 'audio_production',
  ASSEMBLY_EXPORT = 'assembly_export',
}

export type PipelinePhaseState = PipelinePhase | 'idle'

export interface Asset {
  id: string
  project_id: string
  type: AssetTypeValue
  url: string
  file_url?: string | null
  thumbnail_url?: string | null
  status?: string
  metadata: Record<string, unknown>
  shot_id?: string | null
  character_id?: string | null
  location_id?: string | null
  created_at: string
  updated_at?: string
}

export enum AssetType {
  IMAGE = 'image',
  VIDEO = 'video',
  AUDIO = 'audio',
  SCRIPT = 'script',
  THUMBNAIL = 'thumbnail',
}

export type AssetTypeValue =
  | AssetType
  | 'style_frame'
  | 'character_reference'
  | 'character_ref'
  | 'location_background'
  | 'location_ref'
  | 'prop_reference'
  | 'start_frame'
  | 'video_clip'
  | 'audio_dialogue'
  | 'audio_music'
  | 'audio_sfx'

export interface ChatMessage {
  id: string
  project_id: string
  role: ChatRole
  content: string
  created_at: string
}

export enum ChatRole {
  USER = 'user',
  ASSISTANT = 'assistant',
  SYSTEM = 'system',
  AI = 'ai',
}

export interface Domain {
  id: string
  name: string
  description: string | null
  niche: string | null
  created_at: string
}
