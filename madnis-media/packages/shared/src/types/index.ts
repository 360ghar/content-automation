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
  COMPLETED = 'completed',
  ARCHIVED = 'archived',
  FAILED = 'failed',
}

export interface Pipeline {
  id: string
  project_id: string
  status: PipelineStatus
  current_phase: PipelinePhase
  created_at: string
  updated_at: string
}

export enum PipelineStatus {
  PENDING = 'pending',
  RUNNING = 'running',
  PAUSED = 'paused',
  CHECKPOINT = 'checkpoint',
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

export interface Asset {
  id: string
  project_id: string
  type: AssetType
  url: string
  metadata: Record<string, unknown>
  created_at: string
}

export enum AssetType {
  IMAGE = 'image',
  VIDEO = 'video',
  AUDIO = 'audio',
  SCRIPT = 'script',
  THUMBNAIL = 'thumbnail',
}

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
}

export interface Domain {
  id: string
  name: string
  description: string | null
  niche: string | null
  created_at: string
}
