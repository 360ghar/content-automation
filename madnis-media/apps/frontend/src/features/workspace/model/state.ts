import type {
  ActivityEvent as MonitorActivityEvent,
  Asset as MonitorAsset,
  CreativeBrief,
  Phase as MonitorPhase,
  Prompt as MonitorPrompt,
  Shot as MonitorShot,
} from '@madnis-media/contracts'
import type { DashboardData, PipelineResponse, PromptContract } from '../../../services/pipelineService.ts'
import type { Message } from '../../../types/index.ts'

import type {
  GenerationWorkspaceModel,
  GenerationWorkspaceNode,
  GenerationWorkspaceNodeStatus,
  GenerationWorkspaceStage,
  GenerationWorkspaceStageId,
  GenerationWorkspaceStageStatus,
  ProjectWorkspaceBuildInput,
  ProjectWorkspaceModel,
  ProjectWorkspaceMode,
  WorkspacePromptCard,
  WorkspaceQuestion,
  WorkspaceTimelineEntry,
} from './types.ts'

const PHASE_TO_STAGE: Record<string, string> = {
  ideation: 'scripts',
  script_generation: 'scripts',
  asset_generation: 'images',
  shot_prompt_building: 'prompts',
  frame_generation: 'images',
  video_generation: 'videos',
  audio_production: 'audio',
  assembly_export: 'assembly',
}

const STAGE_ORDER: GenerationWorkspaceStageId[] = [
  'scripts',
  'prompts',
  'images',
  'videos',
  'audio',
  'assembly',
]

const STAGE_META: Record<
  GenerationWorkspaceStageId,
  { label: string; description: string }
> = {
  scripts: {
    label: 'Scripts',
    description: 'Ideation, story structure, and brief refinement.',
  },
  prompts: {
    label: 'Prompts',
    description: 'Shot, asset, and generation prompt construction.',
  },
  images: {
    label: 'Images',
    description: 'Reference assets, frames, and visual exploration.',
  },
  videos: {
    label: 'Videos',
    description: 'Shot video generation and clip completion.',
  },
  audio: {
    label: 'Audio',
    description: 'Dialogue, music, and sound effects.',
  },
  assembly: {
    label: 'Assembly',
    description: 'Final assembly, export, and finishing.',
  },
}

function latestTimestamp(...values: Array<string | null | undefined>): string {
  const timestamps = values
    .filter((value): value is string => Boolean(value))
    .sort((left, right) => left.localeCompare(right))
  return timestamps[timestamps.length - 1] || new Date(0).toISOString()
}

function offsetTimestamp(timestamp: string, offsetMs: number): string {
  const parsed = Date.parse(timestamp)
  if (Number.isNaN(parsed)) {
    return timestamp
  }
  return new Date(parsed + offsetMs).toISOString()
}

function normalizeQuestions(raw: unknown): WorkspaceQuestion[] {
  if (!Array.isArray(raw)) {
    return []
  }

  return raw
    .map((item) => {
      if (!item || typeof item !== 'object') {
        return null
      }

      const question = item as Record<string, unknown>
      return {
        question: String(question.question || ''),
        options: Array.isArray(question.options)
          ? question.options.map((option) => ({ label: String(option) }))
          : [],
      }
    })
    .filter((item): item is WorkspaceQuestion => Boolean(item?.question))
}

function normalizeBrief(raw: unknown): CreativeBrief | null {
  if (!raw || typeof raw !== 'object') {
    return null
  }

  const value = raw as Record<string, unknown>
  return {
    title: String(value.title ?? ''),
    logline: String(value.logline ?? ''),
    mainCharacters: Array.isArray(value.main_characters ?? value.mainCharacters)
      ? ((value.main_characters ?? value.mainCharacters) as Record<string, unknown>[]).map((item) => ({
          characterId: String(item.character_id ?? item.characterId ?? ''),
          name: String(item.name ?? ''),
          role: String(item.role ?? ''),
          description: String(item.description ?? ''),
        }))
      : [],
    setting: String(value.setting ?? ''),
    visualTone: String(value.visual_tone ?? value.visualTone ?? ''),
    targetDuration: Number(value.target_duration ?? value.targetDuration ?? 60),
    technicalSpecs:
      (value.technical_specs ?? value.technicalSpecs ?? {}) as Record<string, unknown>,
  }
}

function promptCard(prompt: PromptContract): WorkspacePromptCard {
  return {
    id: prompt.id,
    shotId: prompt.shot_id,
    text: prompt.text,
    negativePrompt: prompt.negative_prompt ?? null,
    generationParams: prompt.generation_params || {},
    references: prompt.references || {},
    updatedAt: prompt.updated_at ?? null,
    phase: prompt.phase ?? null,
    editable: prompt.editable !== false,
    promptType: prompt.prompt_type ?? null,
    entityId: prompt.entity_id ?? null,
    entityType: prompt.entity_type ?? null,
  }
}

function monitorPromptReferences(
  references: Record<string, unknown>,
  details: ProjectWorkspaceBuildInput['details']
): Array<{ thumbnail: string; weight: number }> {
  const output: Array<{ thumbnail: string; weight: number }> = []
  const assetLookup = new Map(
    (details?.assets || []).map((asset) => [
      asset.id,
      asset.thumbnail || asset.fileUrl || '',
    ])
  )

  Object.values(references).forEach((value) => {
    if (typeof value === 'string') {
      const thumbnail =
        value.startsWith('http://') || value.startsWith('https://')
          ? value
          : assetLookup.get(value) || ''
      output.push({ thumbnail, weight: 1 })
      return
    }

    if (Array.isArray(value)) {
      value.forEach((item) => {
        if (typeof item === 'string') {
          const thumbnail =
            item.startsWith('http://') || item.startsWith('https://')
              ? item
              : assetLookup.get(item) || ''
          output.push({ thumbnail, weight: 1 })
          return
        }

        if (!item || typeof item !== 'object') {
          return
        }

        const record = item as Record<string, unknown>
        output.push({
          thumbnail: String(record.thumbnail ?? record.url ?? ''),
          weight: Number(record.weight ?? 1),
        })
      })
      return
    }

    if (value && typeof value === 'object') {
      const record = value as Record<string, unknown>
      output.push({
        thumbnail: String(record.thumbnail ?? record.url ?? ''),
        weight: Number(record.weight ?? 1),
      })
    }
  })

  return output.filter((entry) => Boolean(entry.thumbnail))
}

function toMonitorAssets(details: ProjectWorkspaceBuildInput['details']): MonitorAsset[] {
  return (details?.assets || []).map((asset) => ({
    id: asset.id,
    name: asset.name || asset.type,
    type: asset.type as MonitorAsset['type'],
    thumbnail: asset.thumbnail || asset.fileUrl || '',
    qcScore: asset.qcResult?.score,
    status: asset.status,
    prompt: asset.prompt.positive || asset.prompt.full || undefined,
    isPlaceholder: false,
    streamText: undefined,
  }))
}

function toMonitorShots(details: ProjectWorkspaceBuildInput['details']): MonitorShot[] {
  return (details?.shots || []).map((shot) => ({
    id: shot.id,
    number: shot.number,
    status: shot.status,
    thumbnail:
      shot.frameAsset?.thumbnail ||
      shot.frameAsset?.fileUrl ||
      shot.videoAsset?.thumbnail ||
      shot.videoAsset?.fileUrl ||
      undefined,
    duration: shot.duration,
    prompt: shot.prompt.text,
    qcScore: shot.videoAsset?.qcResult?.score ?? shot.frameAsset?.qcResult?.score,
    motionDescription: shot.cameraMovement,
    videoUrl: shot.videoAsset?.fileUrl,
    frameUrl: shot.frameAsset?.fileUrl,
    isPlaceholder: false,
    streamText: undefined,
  }))
}

function toMonitorPrompts(
  prompts: PromptContract[],
  details: ProjectWorkspaceBuildInput['details']
): MonitorPrompt[] {
  return prompts.map((prompt) => ({
    id: prompt.id,
    text: prompt.text,
    negativePrompt: prompt.negative_prompt ?? undefined,
    type:
      prompt.entity_type === 'audio'
        ? 'audio'
        : prompt.entity_type === 'asset'
          ? 'asset'
          : 'shot',
    references: monitorPromptReferences(prompt.references || {}, details),
    referencesRaw: prompt.references || {},
    params: prompt.generation_params || {},
    status: 'complete',
    phase: prompt.phase || undefined,
    editable: prompt.editable !== false,
    isStreaming: false,
    promptType: prompt.prompt_type || undefined,
    entityId: prompt.entity_id || undefined,
    entityType: prompt.entity_type || undefined,
  }))
}

function toMonitorActivities(dashboard: DashboardData | null): MonitorActivityEvent[] {
  return (dashboard?.recent_activity || []).map((activity) => ({
    id: activity.id,
    timestamp: new Date(activity.timestamp),
    category:
      activity.type === 'error'
        ? 'error'
        : activity.type === 'qc'
          ? 'qc'
          : activity.type === 'generation'
            ? 'generation'
            : 'system',
    message: activity.message,
    status:
      activity.type === 'error'
        ? 'error'
        : activity.type === 'warning'
          ? 'pending'
          : 'success',
    details: undefined,
    relatedItemId: undefined,
  }))
}

function currentPhaseModel(pipeline: PipelineResponse | null): MonitorPhase | null {
  if (!pipeline?.current_phase) {
    return null
  }

  return {
    id: pipeline.current_phase,
    name: pipeline.current_phase.replace(/_/g, ' '),
    status:
      pipeline.status === 'completed'
        ? 'completed'
        : pipeline.status === 'failed'
          ? 'failed'
          : 'in_progress',
    progress: Number(pipeline.progress || 0),
    description: `Current phase: ${pipeline.current_phase.replace(/_/g, ' ')}`,
  }
}

function timelineFromMessages(messages: Message[]): WorkspaceTimelineEntry[] {
  return messages.flatMap((message) => {
    const entries: WorkspaceTimelineEntry[] = [
      {
        id: `message:${message.id}`,
        type: 'chat_message',
        timestamp: message.created_at,
        message,
      },
    ]

    if (message.role !== 'assistant' || !message.metadata) {
      return entries
    }

    if (message.metadata.type === 'clarification_required') {
      entries.push({
        id: `clarification:${message.id}`,
        type: 'clarification_card',
        timestamp: offsetTimestamp(message.created_at, 1),
        messageId: message.id,
        questions: normalizeQuestions(message.metadata.questions),
      })
    }

    if (message.metadata.type === 'brief_ready') {
      const brief = normalizeBrief(message.metadata.creative_brief)
      if (brief) {
        entries.push({
          id: `brief:${message.id}`,
          type: 'brief_card',
          timestamp: offsetTimestamp(message.created_at, 1),
          messageId: message.id,
          brief,
        })
      }
    }

    return entries
  })
}

function timelineFromArtifacts(details: ProjectWorkspaceBuildInput['details']): WorkspaceTimelineEntry[] {
  return (details?.livePacket.artifacts || []).map((artifact) => ({
    id: `artifact:${artifact.id}`,
    type: 'streaming_artifact',
    timestamp: artifact.updatedAt || artifact.createdAt || new Date(0).toISOString(),
    artifact,
  }))
}

function timelineFromPrompts(prompts: PromptContract[]): WorkspaceTimelineEntry[] {
  return prompts.map((prompt) => ({
    id: `prompt:${prompt.id}`,
    type: 'prompt_card',
    timestamp: prompt.updated_at || new Date(0).toISOString(),
    prompt: promptCard(prompt),
  }))
}

function timelineFromAssets(details: ProjectWorkspaceBuildInput['details']): WorkspaceTimelineEntry[] {
  return (details?.assets || []).map((asset) => ({
    id: `asset:${asset.id}`,
    type: 'asset_card',
    timestamp: asset.updatedAt || asset.createdAt || new Date(0).toISOString(),
    asset,
  }))
}

function timelineFromShots(details: ProjectWorkspaceBuildInput['details']): WorkspaceTimelineEntry[] {
  return (details?.shots || []).map((shot) => ({
    id: `shot:${shot.id}`,
    type: 'shot_card',
    timestamp:
      shot.videoAsset?.updatedAt ||
      shot.frameAsset?.updatedAt ||
      shot.videoAsset?.createdAt ||
      shot.frameAsset?.createdAt ||
      new Date(0).toISOString(),
    shot,
  }))
}

function timelineFromActivity(dashboard: DashboardData | null): WorkspaceTimelineEntry[] {
  return (dashboard?.recent_activity || []).map((activity) => ({
    id: `activity:${activity.id}`,
    type: 'activity_event',
    timestamp: activity.timestamp,
    activity,
  }))
}

function timelineSummaries(
  pipeline: PipelineResponse | null,
  baselineTimestamp: string
): WorkspaceTimelineEntry[] {
  if (!pipeline) {
    return []
  }

  const entries: WorkspaceTimelineEntry[] = []
  const stage = pipeline.current_stage || PHASE_TO_STAGE[pipeline.current_phase || ''] || null
  const completedStages = pipeline.completed_stages || []

  if (pipeline.checkpoint_required) {
    entries.push({
      id: `checkpoint:${pipeline.checkpoint_required}`,
      type: 'checkpoint_review',
      timestamp: offsetTimestamp(baselineTimestamp, 1),
      checkpointPhase: pipeline.checkpoint_required,
    })
  }

  if (stage) {
    entries.push({
      id: `stage:${stage}`,
      type: 'stage_boundary',
      timestamp: offsetTimestamp(baselineTimestamp, 2),
      stage,
      completedStages,
    })
  }

  entries.push({
    id: `phase-progress:${pipeline.current_phase || 'idle'}`,
    type: 'phase_progress',
    timestamp: offsetTimestamp(baselineTimestamp, 3),
    status: pipeline.status,
    phase: pipeline.current_phase || null,
    progress: Number(pipeline.progress || 0),
    currentStage: stage,
    completedStages,
  })

  return entries
}

function stageIdFromPhase(phase: string | null | undefined): GenerationWorkspaceStageId {
  const mapped = PHASE_TO_STAGE[String(phase || '').toLowerCase()]
  return (mapped || 'scripts') as GenerationWorkspaceStageId
}

function nodeStatusFromValue(status: string | null | undefined): GenerationWorkspaceNodeStatus {
  const value = String(status || '').toLowerCase()
  if (['generating', 'running', 'in_progress', 'live'].includes(value)) return 'live'
  if (['complete', 'completed', 'passed', 'success'].includes(value)) return 'complete'
  if (['checkpoint', 'warning'].includes(value)) return 'warning'
  if (['failed', 'error'].includes(value)) return 'failed'
  return 'pending'
}

function artifactNodeKind(artifactKind: string): GenerationWorkspaceNode['kind'] {
  const value = artifactKind.toLowerCase()
  if (value.includes('prompt')) return 'prompt'
  if (value.includes('image') || value.includes('video') || value.includes('audio')) return 'asset'
  return 'stream'
}

function assetStageId(assetType: string): GenerationWorkspaceStageId {
  const value = assetType.toLowerCase()
  if (value.includes('audio')) return 'audio'
  if (value.includes('video')) return 'videos'
  return 'images'
}

function stageIdForGenerationItem(
  itemType: string,
  phase: string | null | undefined
): GenerationWorkspaceStageId {
  const normalizedItemType = itemType.toLowerCase()
  if (normalizedItemType.includes('audio')) return 'audio'
  if (normalizedItemType.includes('video')) return 'videos'
  if (
    normalizedItemType.includes('asset') ||
    normalizedItemType.includes('image') ||
    normalizedItemType.includes('frame')
  ) {
    return 'images'
  }
  return stageIdFromPhase(phase)
}

function kindForGenerationItem(itemType: string): GenerationWorkspaceNode['kind'] {
  const normalizedItemType = itemType.toLowerCase()
  if (normalizedItemType.includes('prompt')) return 'prompt'
  if (normalizedItemType.includes('shot') || normalizedItemType.includes('video')) return 'shot'
  if (
    normalizedItemType.includes('asset') ||
    normalizedItemType.includes('image') ||
    normalizedItemType.includes('frame') ||
    normalizedItemType.includes('audio')
  ) {
    return 'asset'
  }
  return 'stream'
}

function selectionForGenerationItem(
  itemType: string,
  itemId: string
): GenerationWorkspaceNode['selection'] {
  const normalizedItemType = itemType.toLowerCase()
  if (!itemId) {
    return undefined
  }
  if (normalizedItemType.includes('prompt')) return undefined
  if (normalizedItemType.includes('shot') || normalizedItemType.includes('video')) {
    return { type: 'shot', id: itemId }
  }
  if (
    normalizedItemType.includes('asset') ||
    normalizedItemType.includes('image') ||
    normalizedItemType.includes('frame') ||
    normalizedItemType.includes('audio')
  ) {
    return { type: 'asset', id: itemId }
  }
  return undefined
}

function relatedIdsForGenerationItem(
  itemType: string,
  itemId: string,
  shotId?: string
): GenerationWorkspaceNode['relatedIds'] {
  const normalizedItemType = itemType.toLowerCase()
  if (normalizedItemType.includes('prompt')) {
    return { promptId: itemId, shotId }
  }
  if (normalizedItemType.includes('shot') || normalizedItemType.includes('video')) {
    return { shotId: itemId }
  }
  if (
    normalizedItemType.includes('asset') ||
    normalizedItemType.includes('image') ||
    normalizedItemType.includes('frame') ||
    normalizedItemType.includes('audio')
  ) {
    return { assetId: itemId, shotId }
  }
  return { shotId }
}

function compareGenerationNodes(
  left: GenerationWorkspaceNode,
  right: GenerationWorkspaceNode
): number {
  if (left.sequence !== undefined || right.sequence !== undefined) {
    if (left.sequence === undefined) return 1
    if (right.sequence === undefined) return -1
    if (left.sequence !== right.sequence) {
      return right.sequence - left.sequence
    }
  }

  const timestampOrder = right.timestamp.localeCompare(left.timestamp)
  if (timestampOrder !== 0) {
    return timestampOrder
  }

  return left.id.localeCompare(right.id)
}

function mergeNodeSequence(
  current: number | undefined,
  incoming: number | undefined
): number | undefined {
  if (current === undefined) return incoming
  if (incoming === undefined) return current
  return Math.max(current, incoming)
}

function mergeGenerationNode(
  current: GenerationWorkspaceNode,
  incoming: GenerationWorkspaceNode
): GenerationWorkspaceNode {
  return {
    ...current,
    ...incoming,
    timestamp: latestTimestamp(current.timestamp, incoming.timestamp),
    visibility: incoming.visibility ?? current.visibility,
    runId: incoming.runId ?? current.runId,
    nodeId: incoming.nodeId ?? current.nodeId,
    sequence: mergeNodeSequence(current.sequence, incoming.sequence),
    parentArtifactId: incoming.parentArtifactId ?? current.parentArtifactId,
    selection: incoming.selection ?? current.selection,
    relatedIds: {
      ...current.relatedIds,
      ...incoming.relatedIds,
    },
  }
}

function trackNode(
  stageBuckets: Map<GenerationWorkspaceStageId, GenerationWorkspaceNode[]>,
  node: GenerationWorkspaceNode
) {
  const current = stageBuckets.get(node.stage) || []
  const existingIndex = current.findIndex((item) => item.id === node.id)
  if (existingIndex >= 0) {
    current[existingIndex] = mergeGenerationNode(current[existingIndex], node)
  } else {
    current.push(node)
  }
  stageBuckets.set(node.stage, current)
}

function generationNodesFromMessages(messages: Message[]): GenerationWorkspaceNode[] {
  return messages.flatMap<GenerationWorkspaceNode>((message) => {
    if (message.role !== 'assistant' || !message.metadata) {
      return []
    }

    if (message.metadata.type === 'clarification_required') {
      const questions = normalizeQuestions(message.metadata.questions)
      return [
        {
          id: `clarification:${message.id}`,
          stage: 'scripts',
          kind: 'clarification',
          status: 'warning',
          title: 'Clarification requested',
          timestamp: message.created_at,
          summary: questions[0]?.question || 'The system needs more direction before continuing.',
          content: message.content,
          visibility: 'default',
          relatedIds: {},
        },
      ]
    }

    if (message.metadata.type === 'brief_ready') {
      const brief = normalizeBrief(message.metadata.creative_brief)
      return [
        {
          id: `brief:${message.id}`,
          stage: 'scripts',
          kind: 'brief',
          status: 'complete',
          title: brief?.title || 'Creative brief ready',
          timestamp: message.created_at,
          summary: brief?.logline || message.content,
          content: message.content,
          visibility: 'default',
          relatedIds: {},
        },
      ]
    }

    return []
  })
}

function generationNodesFromArtifacts(
  details: ProjectWorkspaceBuildInput['details']
): GenerationWorkspaceNode[] {
  return (details?.livePacket.artifacts || []).map((artifact) => ({
    id: artifact.nodeId || `artifact:${artifact.id}`,
    stage: stageIdFromPhase(artifact.phase),
    kind: artifactNodeKind(artifact.artifactKind),
    status: nodeStatusFromValue(artifact.status),
    title: artifact.title || 'Artifact',
    timestamp: artifact.updatedAt || artifact.createdAt || new Date(0).toISOString(),
    summary: artifact.previewText || artifact.fullText || undefined,
    content: artifact.fullText || artifact.previewText || undefined,
    mediaUrl: artifact.url,
    thumbnailUrl: artifact.thumbnailUrl,
    selection: { type: 'artifact', id: artifact.id },
    visibility: artifact.visibility || 'default',
    runId: artifact.runId,
    nodeId: artifact.nodeId,
    sequence: artifact.sequence,
    parentArtifactId: artifact.parentArtifactId,
    relatedIds: { artifactId: artifact.id },
  }))
}

function generationNodesFromLiveGenerations(
  details: ProjectWorkspaceBuildInput['details']
): GenerationWorkspaceNode[] {
  return (details?.livePacket.liveGenerations || []).map((generation) => ({
    id: generation.nodeId || generation.key,
    stage: stageIdForGenerationItem(generation.itemType, generation.phase),
    kind: kindForGenerationItem(generation.itemType),
    status: nodeStatusFromValue(generation.status),
    title: generation.itemName || generation.label || 'Generation',
    timestamp: generation.updatedAt || generation.startedAt || new Date(0).toISOString(),
    summary: generation.streamText || generation.promptText || undefined,
    content: generation.streamText || generation.promptText || undefined,
    mediaUrl: generation.outputUrl,
    thumbnailUrl: generation.thumbnailUrl,
    selection: selectionForGenerationItem(generation.itemType, generation.itemId),
    visibility: generation.visibility || 'default',
    runId: generation.runId,
    nodeId: generation.nodeId,
    sequence: generation.sequence,
    relatedIds: relatedIdsForGenerationItem(
      generation.itemType,
      generation.itemId,
      generation.shotId
    ),
  }))
}

function generationNodesFromPrompts(prompts: PromptContract[]): GenerationWorkspaceNode[] {
  return prompts.map((prompt) => ({
    id: `prompt:${prompt.id}`,
    stage: stageIdFromPhase(prompt.phase || 'shot_prompt_building'),
    kind: 'prompt',
    status: 'complete',
    title: prompt.prompt_type ? `${prompt.prompt_type} prompt` : 'Prompt',
    timestamp: prompt.updated_at || new Date(0).toISOString(),
    summary: prompt.text,
    content: prompt.text,
    visibility: 'default',
    relatedIds: {
      promptId: prompt.id,
      shotId: prompt.entity_type === 'shot' ? prompt.entity_id || undefined : undefined,
      assetId: prompt.entity_type === 'asset' ? prompt.entity_id || undefined : undefined,
    },
  }))
}

function generationNodesFromAssets(
  details: ProjectWorkspaceBuildInput['details']
): GenerationWorkspaceNode[] {
  return (details?.assets || []).map((asset) => ({
    id: `asset:${asset.id}`,
    stage: assetStageId(asset.type),
    kind: 'asset',
    status: nodeStatusFromValue(asset.status),
    title: asset.name || asset.type,
    timestamp: asset.updatedAt || asset.createdAt || new Date(0).toISOString(),
    summary: asset.prompt.positive || asset.prompt.full || undefined,
    mediaUrl: asset.fileUrl,
    thumbnailUrl: asset.thumbnail,
    selection: { type: 'asset', id: asset.id },
    visibility: 'default',
    relatedIds: { assetId: asset.id, shotId: asset.shotId },
  }))
}

function generationNodesFromShots(
  details: ProjectWorkspaceBuildInput['details']
): GenerationWorkspaceNode[] {
  return (details?.shots || []).map((shot) => ({
    id: `shot:${shot.id}`,
    stage: shot.videoAsset ? 'videos' : 'images',
    kind: 'shot',
    status: nodeStatusFromValue(shot.status),
    title: `Shot ${shot.number}`,
    timestamp:
      shot.videoAsset?.updatedAt ||
      shot.frameAsset?.updatedAt ||
      shot.videoAsset?.createdAt ||
      shot.frameAsset?.createdAt ||
      new Date(0).toISOString(),
    summary: shot.actionDescription || shot.prompt.text || shot.emotionalBeat || undefined,
    mediaUrl: shot.videoAsset?.fileUrl || shot.frameAsset?.fileUrl,
    thumbnailUrl: shot.frameAsset?.thumbnail || shot.videoAsset?.thumbnail,
    selection: { type: 'shot', id: shot.id },
    visibility: 'default',
    relatedIds: { shotId: shot.id },
  }))
}

function generationNodesFromActivity(
  dashboard: DashboardData | null,
  pipeline: PipelineResponse | null
): GenerationWorkspaceNode[] {
  const stage = stageIdFromPhase(pipeline?.current_phase || 'script_generation')
  return (dashboard?.recent_activity || []).map((activity) => ({
    id: `activity:${activity.id}`,
    stage,
    kind: 'activity',
    status: activity.type === 'error' ? 'failed' : 'complete',
    title: activity.message,
    timestamp: activity.timestamp,
    summary: activity.type,
    visibility: 'debug',
    relatedIds: {},
  }))
}

function checkpointNode(
  pipeline: PipelineResponse | null,
  baselineTimestamp: string
): GenerationWorkspaceNode[] {
  if (!pipeline?.checkpoint_required) {
    return []
  }

  const stage = stageIdFromPhase(pipeline.checkpoint_required)
  return [
    {
      id: `checkpoint:${pipeline.checkpoint_required}`,
      stage,
      kind: 'checkpoint',
      status: 'warning',
      title: 'Review checkpoint',
      timestamp: offsetTimestamp(baselineTimestamp, 4),
      summary: pipeline.checkpoint_required.replace(/_/g, ' '),
      visibility: 'default',
      relatedIds: {},
    },
  ]
}

function stageStatusForId(
  stageId: GenerationWorkspaceStageId,
  pipeline: PipelineResponse | null
): GenerationWorkspaceStageStatus {
  if (!pipeline) {
    return stageId === 'scripts' ? 'active' : 'upcoming'
  }

  const checkpointStage = pipeline.checkpoint_required
    ? stageIdFromPhase(pipeline.checkpoint_required)
    : null
  if (checkpointStage === stageId) {
    return 'checkpoint'
  }

  if (pipeline.current_stage === stageId) {
    return 'active'
  }

  if ((pipeline.completed_stages || []).includes(stageId)) {
    return 'complete'
  }

  const currentStageIndex = STAGE_ORDER.indexOf(
    (pipeline.current_stage as GenerationWorkspaceStageId | undefined) || 'scripts'
  )
  return STAGE_ORDER.indexOf(stageId) < currentStageIndex ? 'complete' : 'upcoming'
}

function stageProgressForId(
  stageId: GenerationWorkspaceStageId,
  pipeline: PipelineResponse | null
): number {
  if (!pipeline) {
    return stageId === 'scripts' ? 0 : 0
  }
  const currentStage = (pipeline.current_stage as GenerationWorkspaceStageId | undefined) || 'scripts'
  if ((pipeline.completed_stages || []).includes(stageId)) {
    return 100
  }
  if (currentStage === stageId) {
    return Number(pipeline.progress || 0)
  }
  return STAGE_ORDER.indexOf(stageId) < STAGE_ORDER.indexOf(currentStage) ? 100 : 0
}

function stageSummary(
  stageId: GenerationWorkspaceStageId,
  nodes: GenerationWorkspaceNode[],
  stageStatus: GenerationWorkspaceStageStatus
): string {
  if (stageStatus === 'checkpoint') {
    return 'Needs review before continuing.'
  }
  const liveCount = nodes.filter((node) => node.status === 'live').length
  if (liveCount > 0) {
    return `${liveCount} live item${liveCount === 1 ? '' : 's'}`
  }
  if (nodes.length === 0) {
    return STAGE_META[stageId].description
  }
  return `${nodes.length} node${nodes.length === 1 ? '' : 's'}`
}

function activeGenerationNodeId(
  stages: GenerationWorkspaceStage[],
  currentStage: GenerationWorkspaceStageId | null
): string | null {
  const currentStageNodes =
    stages.find((stage) => stage.id === currentStage)?.nodes || []
  const currentLive = [...currentStageNodes]
    .filter((node) => node.status === 'live')
    .sort(compareGenerationNodes)[0]
  if (currentLive) {
    return currentLive.id
  }

  const anyLive = stages
    .flatMap((stage) => stage.nodes)
    .filter((node) => node.status === 'live')
    .sort(compareGenerationNodes)[0]
  if (anyLive) {
    return anyLive.id
  }

  const latestCurrent = [...currentStageNodes].sort(compareGenerationNodes)[0]
  return latestCurrent?.id || null
}

function buildGenerationWorkspaceModel(
  input: ProjectWorkspaceBuildInput
): GenerationWorkspaceModel {
  const stageBuckets = new Map<GenerationWorkspaceStageId, GenerationWorkspaceNode[]>()
  const contentNodes = [
    ...generationNodesFromMessages(input.messages || []),
    ...generationNodesFromArtifacts(input.details),
    ...generationNodesFromLiveGenerations(input.details),
    ...generationNodesFromPrompts(input.prompts || []),
    ...generationNodesFromAssets(input.details),
    ...generationNodesFromShots(input.details),
    ...generationNodesFromActivity(input.dashboard || null, input.pipeline || null),
  ]
  const baselineTimestamp = latestTimestamp(
    input.project?.updated_at,
    ...contentNodes.map((node) => node.timestamp)
  )
  const allNodes = [
    ...contentNodes,
    ...checkpointNode(input.pipeline || null, baselineTimestamp),
  ]

  allNodes.forEach((node) => trackNode(stageBuckets, node))

  const currentStage = input.pipeline?.current_stage
    ? (input.pipeline.current_stage as GenerationWorkspaceStageId)
    : input.pipeline?.current_phase
      ? stageIdFromPhase(input.pipeline.current_phase)
      : null

  const stages = STAGE_ORDER.map((stageId) => {
    const nodes = [...(stageBuckets.get(stageId) || [])].sort(compareGenerationNodes)
    const status = stageStatusForId(stageId, input.pipeline || null)

    return {
      id: stageId,
      label: STAGE_META[stageId].label,
      description: STAGE_META[stageId].description,
      status,
      progress: stageProgressForId(stageId, input.pipeline || null),
      summary: stageSummary(stageId, nodes, status),
      defaultCollapsed: status === 'complete' && nodes.length > 0,
      nodes,
    }
  })

  return {
    currentStage,
    activeNodeId: activeGenerationNodeId(stages, currentStage),
    stages,
  }
}

function sortTimeline(entries: WorkspaceTimelineEntry[]): WorkspaceTimelineEntry[] {
  return [...entries].sort((left, right) => {
    const timestampOrder = left.timestamp.localeCompare(right.timestamp)
    if (timestampOrder !== 0) {
      return timestampOrder
    }
    return left.id.localeCompare(right.id)
  })
}

export function workspaceModeFromPath(pathname: string): ProjectWorkspaceMode {
  if (pathname.endsWith('/details')) {
    return 'review'
  }
  if (pathname.endsWith('/dashboard')) {
    return 'monitor'
  }
  return 'chat'
}

export function workspacePathForMode(projectId: string, mode: ProjectWorkspaceMode): string {
  if (mode === 'review') {
    return `/project/${projectId}/details`
  }
  if (mode === 'monitor') {
    return `/project/${projectId}/dashboard`
  }
  return `/project/${projectId}`
}

export function buildProjectWorkspaceModel(
  input: ProjectWorkspaceBuildInput
): ProjectWorkspaceModel {
  const messages = input.messages || []
  const prompts = input.prompts || []
  const details = input.details || null
  const dashboard = input.dashboard || null
  const pipeline = input.pipeline || null

  const timelineEntries = [
    ...timelineFromMessages(messages),
    ...timelineFromArtifacts(details),
    ...timelineFromPrompts(prompts),
    ...timelineFromAssets(details),
    ...timelineFromShots(details),
    ...timelineFromActivity(dashboard),
  ]

  const summaryBaseline = latestTimestamp(
    input.project?.updated_at,
    ...timelineEntries.map((entry) => entry.timestamp)
  )

  const timeline = sortTimeline([
    ...timelineEntries,
    ...timelineSummaries(pipeline, summaryBaseline),
  ])

  const monitorShots = toMonitorShots(details)

  return {
    project: input.project,
    mode: input.mode,
    connectionStatus: input.connectionStatus,
    timeline,
    generation: buildGenerationWorkspaceModel({
      ...input,
      messages,
      prompts,
      details,
      dashboard,
      pipeline,
    }),
    messages,
    details,
    prompts,
    dashboard,
    pipeline,
    review: {
      projectDetails: details,
    },
    monitor: {
      shots: monitorShots,
      assets: toMonitorAssets(details),
      prompts: toMonitorPrompts(prompts, details),
      activities: toMonitorActivities(dashboard),
      currentlyGenerating: monitorShots.filter((shot) => shot.status === 'generating'),
      generatingProgress: Number(pipeline?.progress || 0),
      estimatedTimeRemaining: 0,
      audioTracks: [],
      currentPhase: currentPhaseModel(pipeline),
    },
  }
}
