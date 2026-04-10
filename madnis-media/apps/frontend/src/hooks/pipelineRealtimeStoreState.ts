import type { CurrentOperation, ShotProgress } from '../types/index.ts'
import type { LiveGenerationContract, PipelineResponse } from '../services/pipelineService.ts'
import { PipelineStatus } from '@madnis-media/shared'

import {
  isBoundaryPipelineStatus,
  isTerminalPipelineStatus,
  normalizePipelineProgress,
  shouldClearLiveGenerationsFromSeed,
} from './pipelineRealtimeState.ts'

export interface PipelineRealtimeSnapshot {
  currentPhase: string | null
  progress: number
  checkpointRequired: string | null
  pipelineError: string | null
  estimatedTimeRemaining: number
  totalCost: number
  liveGenerations: LiveGenerationContract[]
}

export function liveGenerationKey(item: Partial<LiveGenerationContract>): string {
  return String(
    item.key || `${item.phase || 'unknown'}:${item.item_type || 'item'}:${item.item_id || 'unknown'}`
  )
}

export function sortLiveGenerations(items: LiveGenerationContract[]): LiveGenerationContract[] {
  return [...items].sort((a, b) => {
    const left = String(a.updated_at || a.started_at || '')
    const right = String(b.updated_at || b.started_at || '')
    return right.localeCompare(left)
  })
}

export function mergeLiveGenerations(
  current: LiveGenerationContract[],
  incoming: LiveGenerationContract[]
): LiveGenerationContract[] {
  const entries = new Map<string, LiveGenerationContract>()

  current.forEach((item) => {
    entries.set(liveGenerationKey(item), item)
  })

  incoming.forEach((item) => {
    const key = liveGenerationKey(item)
    const existing = entries.get(key)
    entries.set(key, {
      ...(existing || {}),
      ...(item || {}),
      key,
    })
  })

  return sortLiveGenerations(Array.from(entries.values())).slice(0, 200)
}

function operationType(item: LiveGenerationContract): CurrentOperation['type'] {
  if (item.phase === 'script_generation' || item.phase === 'ideation') return 'script'
  if (item.phase === 'assembly_export') return 'assembly'
  if (item.item_type === 'shot_prompt') return 'shot_prompt'
  if (item.item_type === 'frame') return 'frame'
  if (item.item_type === 'video') return 'video'
  if (item.item_type === 'audio') return 'audio'
  return 'asset'
}

function shotStatusForLiveItem(item: LiveGenerationContract): ShotProgress['status'] {
  if (item.status === 'failed') return 'failed'
  if (item.status === 'complete' || item.status === 'completed') return 'complete'
  if (item.status === 'qc') return 'qc'
  if (item.status === 'generating' || item.status === 'running' || item.status === 'checkpoint') {
    return 'generating'
  }
  return 'pending'
}

export function deriveCurrentOperation(
  liveGenerations: LiveGenerationContract[]
): CurrentOperation | null {
  const generatingItem = liveGenerations.find((item) =>
    ['generating', 'running', 'checkpoint'].includes(item.status)
  )
  if (!generatingItem) return null

  return {
    type: operationType(generatingItem),
    itemId: generatingItem.item_id || generatingItem.shot_id || generatingItem.key,
    label: generatingItem.item_name || generatingItem.label || 'Generating',
    progress: Math.max(0, Math.min(Number(generatingItem.progress || 0), 100)),
    phase: generatingItem.phase,
    promptText: generatingItem.prompt_text || undefined,
    streamText: generatingItem.stream_text || undefined,
    thumbnailUrl: generatingItem.thumbnail_url || undefined,
  }
}

export function deriveShotProgress(
  liveGenerations: LiveGenerationContract[]
): Record<string, ShotProgress> {
  const output: Record<string, ShotProgress> = {}
  const relevantItems = sortLiveGenerations(liveGenerations).reverse()

  relevantItems.forEach((item) => {
    const shotId = String(item.shot_id || item.item_id || '')
    if (!shotId) return
    if (item.phase !== 'frame_generation' && item.phase !== 'video_generation') return

    output[shotId] = {
      id: shotId,
      status: shotStatusForLiveItem(item),
      frameUrl:
        item.phase === 'frame_generation'
          ? item.output_url || item.thumbnail_url || undefined
          : output[shotId]?.frameUrl,
      videoUrl:
        item.phase === 'video_generation'
          ? item.output_url || undefined
          : output[shotId]?.videoUrl,
    }
  })

  return output
}

export function applyPipelineStatusSeed(
  snapshot: PipelineRealtimeSnapshot,
  statusSeed?: PipelineResponse
): PipelineRealtimeSnapshot {
  if (!statusSeed) {
    return snapshot
  }

  const nextLiveGenerations =
    Array.isArray(statusSeed.live_generations) && statusSeed.live_generations.length > 0
      ? mergeLiveGenerations(snapshot.liveGenerations, statusSeed.live_generations || [])
      : shouldClearLiveGenerationsFromSeed(statusSeed)
        ? []
        : snapshot.liveGenerations

  return {
    currentPhase: statusSeed.current_phase || null,
    progress: normalizePipelineProgress(statusSeed.progress),
    checkpointRequired:
      statusSeed.status === PipelineStatus.CHECKPOINT
        ? statusSeed.checkpoint_required || statusSeed.current_phase || null
        : statusSeed.checkpoint_required || null,
    pipelineError:
      statusSeed.status === PipelineStatus.COMPLETED ||
      isBoundaryPipelineStatus(statusSeed.status)
        ? null
        : statusSeed.error_message || null,
    estimatedTimeRemaining:
      isTerminalPipelineStatus(statusSeed.status) || isBoundaryPipelineStatus(statusSeed.status)
        ? 0
        : snapshot.estimatedTimeRemaining,
    totalCost: snapshot.totalCost,
    liveGenerations: nextLiveGenerations,
  }
}
