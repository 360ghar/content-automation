import type {
  ProjectStatus,
  ProjectConfig,
  PipelineStatus,
  PipelinePhase,
  AssetType,
  ChatRole,
  GenerationStatus,
} from '@madnis-media/shared'

export interface User {
  id: string
  email: string
  full_name: string | null
  avatar_url: string | null
  created_at: string
  updated_at: string
}

export interface Session {
  access_token: string
  refresh_token: string
  expires_at: number
  user: User
}

export interface SignupResponse {
  message: string
  requires_email_confirmation: boolean
  email?: string
  access_token?: string
  refresh_token?: string
  token_type?: string
  expires_in?: number
  session?: Session
  user?: User
}

export interface CharacterSummary {
  character_id: string
  name: string
  role: string
  description?: string
}

export interface MasterScript {
  metadata?: Record<string, unknown>
  style_guide?: Record<string, unknown>
  characters?: Record<string, CharacterDefinition>
  locations?: Record<string, unknown>
  props?: Record<string, unknown>
  shots?: unknown[]
}

export type { GenerationStatus }

export interface CharacterDefinition {
  characterId: string
  name: string
  role: string
  description?: string
  demographics?: {
    age?: string
    gender?: string
    ethnicity?: string
    bodyType?: string
  }
  facialFeatures?: {
    skinTone?: string
    eyeColor?: string
    eyeShape?: string
    distinguishingFeatures?: string[]
  }
}

export interface Project {
  id: string
  owner_id?: string
  name: string
  description: string | null
  status: ProjectStatus
  created_at: string
  updated_at: string
  thumbnail_url?: string
  shots_count?: number
  assets_count?: number
  master_script?: MasterScript
  config?: ProjectConfig
}

export interface CreateProjectInput {
  name: string
  description?: string
  domain_id?: string
  aspect_ratio?: string
  resolution?: string
  frame_rate?: number
  target_duration?: number | null
  target_stage?: string
  skip_audio?: boolean
  qc_required?: boolean
  require_approval?: boolean
}

export interface UpdateProjectInput {
  name?: string
  description?: string
  status?: ProjectStatus
}

export interface Pipeline {
  id: string
  project_id: string
  status: PipelineStatus
  current_phase: PipelinePhase
  created_at: string
  updated_at: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  created_at: string
  isStreaming?: boolean
  metadata?: Record<string, unknown>
}

export interface ChatMessage {
  id: string
  project_id: string
  role: ChatRole
  content: string
  created_at: string
  metadata?: Record<string, unknown>
}

export interface Shot {
  id: string
  shot_id?: string
  shot_type?: string
  order_index?: number
  action_description?: string
  duration_seconds?: number
  camera_movement?: string
  location_id?: string
  characters_present?: unknown[]
  status: GenerationStatus
  thumbnail_url?: string
  video_url?: string
  frame_generation_prompt?: string
  shot_prompt?: string
  metadata?: Record<string, unknown>
  created_at?: string
  updated_at?: string
  // Legacy aliases for backward compatibility
  /** @deprecated Use order_index */ sequence?: number
  /** @deprecated Use action_description */ description?: string
  /** @deprecated Use duration_seconds */ duration?: number
  assets?: string[]
}

export interface Asset {
  id: string
  type: AssetType
  url?: string
  file_url?: string | null
  thumbnail_url?: string
  status?: GenerationStatus
  metadata: Record<string, unknown>
  created_at: string
  project_id?: string
}

export interface ActivityEntry {
  id: string
  type: 'info' | 'success' | 'warning' | 'error'
  message: string
  timestamp: string
  details?: Record<string, unknown>
}

// Shot progress tracking
export interface ShotProgress {
  id: string
  status: GenerationStatus | 'qc'
  frameUrl?: string
  videoUrl?: string
  qcScore?: number
  error?: string
}

// Current operation being performed
export interface CurrentOperation {
  type: 'asset' | 'frame' | 'video' | 'audio' | 'qc' | 'script' | 'shot_prompt' | 'assembly'
  itemId: string
  label: string
  progress: number
  phase?: string
  promptText?: string
  streamText?: string
  thumbnailUrl?: string
}

export interface CheckpointData {
  phase: PipelinePhase
  progress: number
  shots: Shot[]
  assets: Asset[]
  decisions: Record<string, unknown>
  timestamp: string
}

export interface IdeaDocument {
  title: string
  logline: string
  synopsis: string
  targetAudience: string[]
  keyThemes: string[]
  tone: string
  duration: string
  format: string
}

export interface ConfidenceScores {
  overall: number
  clarity: number
  feasibility: number
  marketFit: number
  originality: number
}

export interface Domain {
  id: string
  name: string
  description: string | null
  niche: string | null
  created_at: string
}

export interface Toast {
  id: string
  type: 'success' | 'error' | 'warning' | 'info'
  title: string
  message?: string
  duration?: number
}

export type Theme = 'light' | 'dark' | 'system'

// ============================================================================
// BILLING TYPES
// ============================================================================

export type SubscriptionTier = 'free' | 'pro' | 'enterprise'
export type SubscriptionStatus = 'active' | 'canceled' | 'past_due' | 'trialing' | 'incomplete' | 'incomplete_expired' | 'unpaid' | 'paused'
export type PaymentMethodType = 'card' | 'paypal'
export type InvoiceStatus = 'paid' | 'pending' | 'failed' | 'void' | 'refunded'

export interface Plan {
  id: string
  name: string
  tier: SubscriptionTier
  description: string | null
  price_monthly: number
  price_yearly: number
  currency: string
  features: string[]
  limits: Record<string, unknown>
  is_active: boolean
  sort_order: number
  created_at: string
  updated_at: string
}

export interface Subscription {
  id: string
  user_id: string
  plan_id: string
  plan?: Plan
  status: SubscriptionStatus
  current_period_start: string | null
  current_period_end: string | null
  cancel_at_period_end: boolean
  canceled_at: string | null
  trial_start: string | null
  trial_end: string | null
  created_at: string
  updated_at: string
}

export interface PaymentMethod {
  id: string
  user_id: string
  type: PaymentMethodType
  brand: string | null
  last_four: string | null
  expiry_month: number | null
  expiry_year: number | null
  is_default: boolean
  billing_name: string | null
  billing_email: string | null
  created_at: string
  updated_at: string
}

export interface Invoice {
  id: string
  user_id: string
  subscription_id: string | null
  amount: number
  currency: string
  status: InvoiceStatus
  description: string | null
  invoice_number: string | null
  invoice_date: string
  period_start: string | null
  period_end: string | null
  paid_at: string | null
  pdf_url: string | null
  created_at: string
}

export interface UsageStats {
  projects_count: number
  storage_used_bytes: number
  storage_limit_bytes: number
  monthly_spend: number
}

export { ProjectStatus, PipelineStatus, PipelinePhase, AssetType, ChatRole }
