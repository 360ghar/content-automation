function optionalString(...values: unknown[]): string | undefined {
  for (const value of values) {
    if (typeof value !== 'string') {
      continue
    }

    const trimmed = value.trim()
    if (trimmed) {
      return trimmed
    }
  }

  return undefined
}

function optionalNumber(...values: unknown[]): number | undefined {
  for (const value of values) {
    const normalized = Number(value)
    if (Number.isFinite(normalized)) {
      return normalized
    }
  }

  return undefined
}

type LiveGenerationVisibility = 'default' | 'debug'

interface NormalizedLiveGenerationPayload {
  key: string
  runId?: string
  nodeId?: string
  sequence?: number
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
  visibility?: LiveGenerationVisibility
}

function normalizeLiveGenerationPayload(
  payload: Record<string, unknown>
): NormalizedLiveGenerationPayload {
  const phase = String(payload.phase || '')
  const itemType = String(payload.item_type || payload.itemType || 'item')
  const itemId = String(payload.item_id || payload.itemId || payload.shot_id || payload.shotId || '')
  const itemName = String(payload.item_name || payload.itemName || payload.label || 'Generation')
  const visibilityValue = optionalString(payload.visibility)

  return {
    key: String(payload.key || `${phase || 'unknown'}:${itemType}:${itemId || 'unknown'}`),
    runId: optionalString(payload.run_id, payload.runId),
    nodeId: optionalString(payload.node_id, payload.nodeId),
    sequence: optionalNumber(payload.sequence),
    phase,
    itemType,
    itemId,
    itemName,
    status: String(payload.status || 'pending'),
    progress: Number(payload.progress ?? 0),
    promptText: optionalString(payload.prompt_text, payload.promptText),
    streamText: optionalString(payload.stream_text, payload.streamText),
    outputUrl: optionalString(payload.output_url, payload.outputUrl),
    thumbnailUrl: optionalString(payload.thumbnail_url, payload.thumbnailUrl),
    metadata:
      payload.metadata && typeof payload.metadata === 'object'
        ? (payload.metadata as Record<string, unknown>)
        : undefined,
    startedAt: optionalString(payload.started_at, payload.startedAt),
    updatedAt: optionalString(payload.updated_at, payload.updatedAt) || new Date().toISOString(),
    shotId: optionalString(payload.shot_id, payload.shotId),
    shotIndex: optionalNumber(payload.shot_index, payload.shotIndex),
    totalShots: optionalNumber(payload.total_shots, payload.totalShots),
    label: optionalString(payload.label),
    visibility:
      visibilityValue === 'debug' || visibilityValue === 'default'
        ? (visibilityValue as LiveGenerationVisibility)
        : undefined,
  }
}

export function toPipelineLiveGeneration(payload: Record<string, unknown>) {
  const normalized = normalizeLiveGenerationPayload(payload)
  return {
    key: normalized.key,
    phase: normalized.phase,
    run_id: normalized.runId,
    node_id: normalized.nodeId,
    sequence: normalized.sequence,
    item_type: normalized.itemType,
    item_id: normalized.itemId,
    item_name: normalized.itemName,
    status: normalized.status,
    progress: normalized.progress,
    prompt_text: normalized.promptText,
    stream_text: normalized.streamText,
    output_url: normalized.outputUrl,
    thumbnail_url: normalized.thumbnailUrl,
    metadata: normalized.metadata,
    started_at: normalized.startedAt,
    updated_at: normalized.updatedAt,
    shot_id: normalized.shotId,
    shot_index: normalized.shotIndex,
    total_shots: normalized.totalShots,
    label: normalized.label,
    visibility: normalized.visibility,
  }
}

export function toProjectDetailsLiveGeneration(payload: Record<string, unknown>) {
  const normalized = normalizeLiveGenerationPayload(payload)
  return {
    key: normalized.key,
    runId: normalized.runId,
    nodeId: normalized.nodeId,
    sequence: normalized.sequence,
    phase: normalized.phase,
    itemType: normalized.itemType,
    itemId: normalized.itemId,
    itemName: normalized.itemName,
    status: normalized.status,
    progress: normalized.progress,
    promptText: normalized.promptText,
    streamText: normalized.streamText,
    outputUrl: normalized.outputUrl,
    thumbnailUrl: normalized.thumbnailUrl,
    metadata: normalized.metadata,
    startedAt: normalized.startedAt,
    updatedAt: normalized.updatedAt,
    shotId: normalized.shotId,
    shotIndex: normalized.shotIndex,
    totalShots: normalized.totalShots,
    label: normalized.label,
    visibility: normalized.visibility,
  }
}
