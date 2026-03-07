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
  isPlaceholder?: boolean
  streamText?: string
}

export interface Asset {
  id: string
  name: string
  type: AssetType
  thumbnail: string
  qcScore?: number
  status: ShotStatus
  prompt?: string
  isPlaceholder?: boolean
  streamText?: string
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
  phase?: string
  editable?: boolean
  isStreaming?: boolean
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

// ============================================================================
// PROJECT DETAILS TYPES
// ============================================================================

export interface ReferenceImage {
  id: string
  url: string
  thumbnail: string
  type: 'style_frame' | 'character_ref' | 'location_ref' | 'start_frame' | 'composition'
  name: string
  weight: number
}

export interface QCResult {
  score: number
  passed: boolean
  issues: string[]
  suggestions: string[]
}

export interface GenerationAttempt {
  id: string
  attemptNumber: number
  status: ShotStatus
  promptText?: string
  negativePrompt?: string
  fullPrompt?: string
  generationParams: Record<string, unknown>
  provider?: string
  model?: string
  seed?: number
  inferenceTimeMs?: number
  errorMessage?: string
  qcScore?: number
  qcIssues: string[]
  qcSuggestions: string[]
  createdAt: string
  assetUrl?: string
  assetThumbnail?: string
}

export interface AssetPrompt {
  positive: string
  negative: string
  full: string
}

export interface AssetDetails {
  id: string
  type: string
  name: string
  status: ShotStatus
  thumbnail?: string
  fileUrl?: string
  prompt: AssetPrompt
  generationParams: {
    provider?: string
    model?: string
    seed?: number
    width?: number
    height?: number
    steps?: number
    cfgScale?: number
    [key: string]: unknown
  }
  references: ReferenceImage[]
  qcResult?: QCResult
  generationHistory: GenerationAttempt[]
  createdAt?: string
  updatedAt?: string
  inferenceTimeMs?: number
  shotId?: string
  characterId?: string
  locationId?: string
}

export interface DialogueLine {
  characterId: string
  characterName: string
  line: string
  emotion?: string
  deliveryNote?: string
}

export interface ShotDetails {
  id: string
  number: number
  status: ShotStatus
  duration: number
  shotType: string
  cameraMovement?: string
  actionDescription?: string
  emotionalBeat?: string
  dialogue: DialogueLine[]
  charactersPresent: string[]
  locationId?: string
  continuityNotes: string[]
  prompt: {
    text: string
    negative: string
    params: Record<string, unknown>
    references: Record<string, unknown>
  }
  frameAsset?: AssetDetails
  videoAsset?: AssetDetails
  audioAssets: AssetDetails[]
  characterRefs: AssetDetails[]
  locationRef?: AssetDetails
  continuityChain: {
    previousShot?: { id: string; number: number; thumbnail?: string }
    nextShot?: { id: string; number: number; thumbnail?: string }
  }
}

export interface PhaseDetails {
  phase: string
  phaseNumber: number
  status: PhaseStatus
  startedAt?: string
  completedAt?: string
  durationSeconds?: number
  inputs: Record<string, unknown>
  outputs: Record<string, unknown>
  events: PipelineEvent[]
  error?: string
}

export interface LiveGeneration {
  key: string
  phase: string
  itemType: string
  itemId: string
  itemName: string
  status: string
  progress: number
  promptText?: string
  streamText?: string
  outputUrl?: string
  thumbnailUrl?: string
  metadata?: Record<string, unknown>
  startedAt?: string
  updatedAt?: string
  shotId?: string
  shotIndex?: number
  totalShots?: number
  label?: string
}

export interface ProjectArtifact {
  id: string
  phase: string
  sourceType: string
  sourceId: string
  artifactKind: string
  title: string
  status: string
  createdAt: string
  updatedAt: string
  previewText?: string
  fullText?: string
  url?: string
  thumbnailUrl?: string
  mimeType?: string
  metadata: Record<string, unknown>
  parentArtifactId?: string
}

export interface LivePacket {
  currentPhase?: string | null
  overallProgress: number
  liveGenerations: LiveGeneration[]
  artifacts: ProjectArtifact[]
}

export type ArtifactInspectorSelection =
  | { type: 'artifact'; id: string }
  | { type: 'asset'; id: string }
  | { type: 'shot'; id: string }

export interface PipelineEvent {
  id: string
  timestamp: Date
  eventType: string
  phase: number
  payload: Record<string, unknown>
}

export interface IdeaDocument {
  rawIdea: string
  clarifications: Array<{ question: string; answer: string }>
  creativeSummary: string
  dimensionScores: Record<string, number>
  totalConfidence: number
}

export interface CreativeBrief {
  title: string
  logline: string
  mainCharacters: Array<{
    characterId: string
    name: string
    role: string
    description: string
  }>
  setting: string
  visualTone: string
  targetDuration: number
  technicalSpecs: Record<string, unknown>
}

export interface ProjectMetadata {
  title: string
  logline?: string
  genre?: string
  subGenre?: string
  overallTone?: string
  targetDuration?: number
  targetFps?: number
  aspectRatio?: string
  primaryLanguage?: string
}

export interface StyleGuide {
  visualAesthetic?: string
  colorGrading?: {
    temperature?: string
    contrast?: string
    saturation?: string
  }
  cameraStyle?: {
    movement?: string
    focalLength?: string
    depthOfField?: string
  }
}

export interface CharacterDefinition {
  characterId: string
  name: string
  role: string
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
  hair?: {
    color?: string
    texture?: string
    length?: string
    style?: string
  }
  voiceProfile?: {
    pitch?: string
    warmth?: string
    accent?: string
    pace?: string
  }
}

export interface LocationDefinition {
  locationId: string
  name: string
  category: 'interior' | 'exterior' | 'hybrid'
  defaultTimeOfDay?: string
  defaultWeather?: string
  ambientMood?: string
  keyVisualElements: string[]
  lightingNotes?: {
    primarySource?: string
    colorTemperature?: string
    shadowQuality?: string
  }
}

export interface MasterScript {
  metadata: ProjectMetadata
  styleGuide: StyleGuide
  characters: Record<string, CharacterDefinition>
  locations: Record<string, LocationDefinition>
  props: Record<string, unknown>
  shots: unknown[]
}

export interface GenerationStats {
  totalAssets: number
  successful: number
  failed: number
  avgQcScore: number
  successRate: number
}

export interface ProjectDetails {
  projectId: string
  projectName: string
  ideaDocument: IdeaDocument
  creativeBrief: CreativeBrief
  masterScript: MasterScript
  phases: PhaseDetails[]
  assets: AssetDetails[]
  shots: ShotDetails[]
  generationStats: GenerationStats
  livePacket: LivePacket
}

export interface PromptVersion {
  versionNumber: number
  promptText: string
  negativePrompt?: string
  generationParams: Record<string, unknown>
  referencesUsed: string[]
  changeReason?: string
  userFeedback?: string
  createdAt: string
}

export interface PromptDetails {
  current: {
    id: string
    text: string
    negativePrompt: string
    generationParams: Record<string, unknown>
    assetReferences: Record<string, unknown>
    updatedAt?: string
  }
  versions: PromptVersion[]
  generatedAssets: Array<{
    id: string
    type: string
    name: string
    thumbnail?: string
    status: string
    createdAt?: string
  }>
}
