export type PhaseStatus = 'completed' | 'in_progress' | 'pending' | 'failed'
export type ShotStatus = 'complete' | 'generating' | 'pending' | 'warning' | 'failed'
export type AssetType = 'style_frame' | 'character_ref' | 'location_ref' | 'start_frame'
export type AudioType = 'dialogue' | 'music' | 'sfx'

export interface Phase {
  id: string
  name: string
  status: PhaseStatus
  duration?: number
  progress?: number
  description: string
}

export interface Shot {
  id: string
  number: number
  status: ShotStatus
  thumbnail?: string
  duration?: number
  prompt: string
  qcScore?: number
  motionDescription?: string
  videoUrl?: string
  frameUrl?: string
}

export interface Asset {
  id: string
  name: string
  type: AssetType
  thumbnail: string
  qcScore?: number
  status: ShotStatus
  prompt?: string
}

export interface AudioTrack {
  id: string
  name: string
  type: AudioType
  character?: string
  mood?: string
  tempo?: string
  duration?: number
  status: ShotStatus
  waveformUrl?: string
}

export interface ActivityEvent {
  id: string
  timestamp: Date
  category: 'generation' | 'qc' | 'system' | 'error'
  message: string
  status: 'success' | 'error' | 'pending' | 'running'
  details?: string
  relatedItemId?: string
}

export interface Prompt {
  id: string
  text: string
  type: 'asset' | 'shot' | 'audio'
  qcScore?: number
  references: { thumbnail: string; weight: number }[]
  params?: Record<string, unknown>
  status: ShotStatus
}

export interface PipelineState {
  projectId: string
  projectName: string
  currentPhase: number
  totalCost: number
  elapsedTime: number
  estimatedTimeRemaining: number
  phases: Phase[]
  shots: Shot[]
  assets: Asset[]
  audioTracks: AudioTrack[]
  activities: ActivityEvent[]
  prompts: Prompt[]
  isPaused: boolean
}
