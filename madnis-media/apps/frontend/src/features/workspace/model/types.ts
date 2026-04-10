import type {
  ActivityEvent as MonitorActivityEvent,
  Asset as MonitorAsset,
  ArtifactInspectorSelection,
  AssetDetails,
  CreativeBrief,
  Phase as MonitorPhase,
  ProjectArtifact,
  ProjectDetails,
  Prompt as MonitorPrompt,
  Shot as MonitorShot,
  ShotDetails,
} from '@madnis-media/contracts'
import type { DashboardData, PipelineResponse, PromptContract } from '../../../services/pipelineService.ts'
import type { Message, Project } from '../../../types/index.ts'

export type ProjectWorkspaceMode = 'chat' | 'review' | 'monitor'
export type WorkspaceConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error'
export type GenerationWorkspaceStageId =
  | 'scripts'
  | 'prompts'
  | 'images'
  | 'videos'
  | 'audio'
  | 'assembly'

export type GenerationWorkspaceNodeKind =
  | 'stream'
  | 'brief'
  | 'clarification'
  | 'prompt'
  | 'asset'
  | 'shot'
  | 'checkpoint'
  | 'activity'

export type GenerationWorkspaceNodeStatus =
  | 'live'
  | 'complete'
  | 'warning'
  | 'failed'
  | 'pending'

export type GenerationWorkspaceStageStatus =
  | 'active'
  | 'checkpoint'
  | 'complete'
  | 'upcoming'

export interface WorkspaceQuestionOption {
  label: string
}

export interface WorkspaceQuestion {
  question: string
  options: WorkspaceQuestionOption[]
}

interface WorkspaceTimelineEntryBase {
  id: string
  type:
    | 'chat_message'
    | 'clarification_card'
    | 'brief_card'
    | 'phase_progress'
    | 'streaming_artifact'
    | 'prompt_card'
    | 'asset_card'
    | 'shot_card'
    | 'stage_boundary'
    | 'checkpoint_review'
    | 'activity_event'
  timestamp: string
}

export interface WorkspaceChatMessageEntry extends WorkspaceTimelineEntryBase {
  type: 'chat_message'
  message: Message
}

export interface WorkspaceClarificationEntry extends WorkspaceTimelineEntryBase {
  type: 'clarification_card'
  messageId: string
  questions: WorkspaceQuestion[]
}

export interface WorkspaceBriefEntry extends WorkspaceTimelineEntryBase {
  type: 'brief_card'
  messageId: string
  brief: CreativeBrief
}

export interface WorkspacePhaseProgressEntry extends WorkspaceTimelineEntryBase {
  type: 'phase_progress'
  status: string
  phase: string | null
  progress: number
  currentStage: string | null
  completedStages: string[]
}

export interface WorkspaceStreamingArtifactEntry extends WorkspaceTimelineEntryBase {
  type: 'streaming_artifact'
  artifact: ProjectArtifact
}

export interface WorkspacePromptCard {
  id: string
  shotId: string
  text: string
  negativePrompt: string | null
  generationParams: Record<string, unknown>
  references: Record<string, unknown>
  updatedAt: string | null
  phase: string | null
  editable: boolean
  promptType: string | null
  entityId: string | null
  entityType: string | null
}

export interface WorkspacePromptEntry extends WorkspaceTimelineEntryBase {
  type: 'prompt_card'
  prompt: WorkspacePromptCard
}

export interface WorkspaceAssetEntry extends WorkspaceTimelineEntryBase {
  type: 'asset_card'
  asset: AssetDetails
}

export interface WorkspaceShotEntry extends WorkspaceTimelineEntryBase {
  type: 'shot_card'
  shot: ShotDetails
}

export interface WorkspaceStageBoundaryEntry extends WorkspaceTimelineEntryBase {
  type: 'stage_boundary'
  stage: string
  completedStages: string[]
}

export interface WorkspaceCheckpointEntry extends WorkspaceTimelineEntryBase {
  type: 'checkpoint_review'
  checkpointPhase: string
}

export interface WorkspaceActivityEntry extends WorkspaceTimelineEntryBase {
  type: 'activity_event'
  activity: DashboardData['recent_activity'][number]
}

export type WorkspaceTimelineEntry =
  | WorkspaceChatMessageEntry
  | WorkspaceClarificationEntry
  | WorkspaceBriefEntry
  | WorkspacePhaseProgressEntry
  | WorkspaceStreamingArtifactEntry
  | WorkspacePromptEntry
  | WorkspaceAssetEntry
  | WorkspaceShotEntry
  | WorkspaceStageBoundaryEntry
  | WorkspaceCheckpointEntry
  | WorkspaceActivityEntry

export interface GenerationWorkspaceNode {
  id: string
  stage: GenerationWorkspaceStageId
  kind: GenerationWorkspaceNodeKind
  status: GenerationWorkspaceNodeStatus
  title: string
  timestamp: string
  summary?: string
  content?: string
  mediaUrl?: string
  thumbnailUrl?: string
  selection?: ArtifactInspectorSelection
  visibility: 'default' | 'debug'
  runId?: string
  nodeId?: string
  sequence?: number
  parentArtifactId?: string
  relatedIds: {
    artifactId?: string
    assetId?: string
    shotId?: string
    promptId?: string
  }
}

export interface GenerationWorkspaceStage {
  id: GenerationWorkspaceStageId
  label: string
  description: string
  status: GenerationWorkspaceStageStatus
  progress: number
  summary: string
  defaultCollapsed: boolean
  nodes: GenerationWorkspaceNode[]
}

export interface GenerationWorkspaceModel {
  currentStage: GenerationWorkspaceStageId | null
  activeNodeId: string | null
  stages: GenerationWorkspaceStage[]
}

export interface ProjectWorkspaceBuildInput {
  mode: ProjectWorkspaceMode
  connectionStatus: WorkspaceConnectionStatus
  project: Project | null
  messages: Message[]
  details?: ProjectDetails | null
  prompts?: PromptContract[]
  dashboard?: DashboardData | null
  pipeline?: PipelineResponse | null
}

export interface ProjectWorkspaceMonitorModel {
  shots: MonitorShot[]
  assets: MonitorAsset[]
  prompts: MonitorPrompt[]
  activities: MonitorActivityEvent[]
  currentlyGenerating: MonitorShot[]
  generatingProgress: number
  estimatedTimeRemaining: number
  audioTracks: []
  currentPhase: MonitorPhase | null
}

export interface ProjectWorkspaceModel {
  project: Project | null
  mode: ProjectWorkspaceMode
  connectionStatus: WorkspaceConnectionStatus
  timeline: WorkspaceTimelineEntry[]
  generation: GenerationWorkspaceModel
  messages: Message[]
  details: ProjectDetails | null
  prompts: PromptContract[]
  dashboard: DashboardData | null
  pipeline: PipelineResponse | null
  review: {
    projectDetails: ProjectDetails | null
  }
  monitor: ProjectWorkspaceMonitorModel
}
