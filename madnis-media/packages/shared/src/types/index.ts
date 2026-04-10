export interface ProjectConfig {
  aspect_ratio: string
  target_resolution: string
  frame_rate: number
  target_duration?: number | null
  target_stage: string
  skip_audio: boolean
  qc_required: boolean
  require_approval: boolean
}

export interface Project {
  id: string
  name: string
  description: string | null
  status: ProjectStatus
  config?: ProjectConfig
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

export const PIPELINE_PHASE_ORDER: PipelinePhase[] = [
  PipelinePhase.IDEATION,
  PipelinePhase.SCRIPT_GENERATION,
  PipelinePhase.ASSET_GENERATION,
  PipelinePhase.SHOT_PROMPT_BUILDING,
  PipelinePhase.FRAME_GENERATION,
  PipelinePhase.VIDEO_GENERATION,
  PipelinePhase.AUDIO_PRODUCTION,
  PipelinePhase.ASSEMBLY_EXPORT,
]

export interface Asset {
  id: string
  project_id: string
  type: AssetTypeValue
  url?: string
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
  | 'character_ref' // alias for character_reference
  | 'location_background'
  | 'location_ref' // alias for location_background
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
  metadata?: Record<string, unknown>
}

export enum ChatRole {
  USER = 'user',
  ASSISTANT = 'assistant',
  SYSTEM = 'system',
  /** @deprecated Use ASSISTANT instead. Kept for backward compatibility with older DB records. */
  AI = 'ai',
}

export interface Domain {
  id: string
  name: string
  description: string | null
  niche: string | null
  created_at: string
}

export interface ShotDefinition {
  id: string
  shot_id: string
  project_id: string
  order_index: number
  description: string
  duration_seconds: number
  character_ids: string[]
  location_id: string | null
  camera_angle?: string
  camera_movement?: string
  dialogue?: string | null
  status: string
  metadata?: Record<string, unknown>
}

export interface GenerationAttempt {
  id: string
  project_id: string
  phase: PipelinePhase
  entity_id?: string
  entity_type?: string
  provider: string
  status: 'pending' | 'success' | 'failed'
  inference_time_ms?: number
  generation_params?: Record<string, unknown>
  error_message?: string | null
  created_at: string
}

export type GenerationStatus =
  | 'pending'
  | 'pending_approval'
  | 'running'
  | 'paused'
  | 'generating'
  | 'processing'
  | 'complete' // alias for 'completed'; new code should use 'completed'
  | 'completed'
  | 'approved'
  | 'rejected'
  | 'regenerating'
  | 'cancelled'
  | 'failed'

// ============================================================================
// WebSocket Event Types
// ============================================================================

export enum WebSocketEventType {
  PIPELINE_STARTED = 'pipeline_started',
  PIPELINE_PHASE_CHANGED = 'pipeline_phase_changed',
  PHASE_CHANGED = 'phase_changed',
  PIPELINE_PROGRESS = 'pipeline_progress',
  PIPELINE_COMPLETE = 'pipeline_complete',
  PIPELINE_ERROR = 'pipeline_error',
  ASSET_GENERATED = 'asset_generated',
  ASSET_QC_RESULT = 'asset_qc_result',
  SHOT_FRAME_COMPLETE = 'shot_frame_complete',
  SHOT_VIDEO_COMPLETE = 'shot_video_complete',
  SHOT_FAILED = 'shot_failed',
  CHECKPOINT_REACHED = 'checkpoint_reached',
  COST_UPDATED = 'cost_updated',
  TIME_ESTIMATE = 'time_estimate',
  PROCESSING_LOG = 'processing_log',
  ARTIFACT_UPSERT = 'artifact_upsert',
  ARTIFACT_DELTA = 'artifact_delta',
  ARTIFACT_COMPLETE = 'artifact_complete',
  SHOT_GENERATION_STARTED = 'shot_generation_started',
  PHASE_ITEM_PROGRESS = 'phase_item_progress',
  STAGE_COMPLETE = 'stage_complete',
  SCOPE_REACHED = 'scope_reached',
  PIPELINE_CHAT_MESSAGE = 'pipeline_chat_message',
  MEDIA_GENERATION_STARTED = 'media_generation_started',
  MEDIA_GENERATION_COMPLETE = 'media_generation_complete',
}

export interface AuditLogEntry {
  id: string
  project_id: string
  phase: string
  action: string
  details?: Record<string, unknown>
  created_at: string
}
