import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { PipelineStatus } from '@madnis-media/shared'
import { websocketService } from '@/services/websocketService'
import type { LiveGenerationContract, PipelineResponse } from '@/services/pipelineService'
import type { ActivityEntry, CurrentOperation, ShotProgress } from '@/types'
import { usePipelineStore } from '@/stores/pipelineStore'
import { resolveArtifactTextContent, usePipelineChatStore } from '@/stores/pipelineChatStore'
import {
  isBoundaryPipelineStatus,
  isTerminalPipelineStatus,
  normalizePipelineProgress,
  shouldClearLiveGenerationsFromSeed,
} from './pipelineRealtimeState'

function liveGenerationKey(item: Partial<LiveGenerationContract>): string {
  return String(item.key || `${item.phase || 'unknown'}:${item.item_type || 'item'}:${item.item_id || 'unknown'}`)
}

function sortLiveGenerations(items: LiveGenerationContract[]): LiveGenerationContract[] {
  return [...items].sort((a, b) => {
    const left = String(a.updated_at || a.started_at || '')
    const right = String(b.updated_at || b.started_at || '')
    return right.localeCompare(left)
  })
}

function mergeLiveGenerations(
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

function toActivityEntry(
  type: ActivityEntry['type'],
  message: string,
  details?: Record<string, unknown>
): ActivityEntry {
  return {
    id: `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    type,
    message,
    timestamp: new Date().toISOString(),
    details,
  }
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

function normalizeLiveGeneration(payload: Record<string, unknown>): LiveGenerationContract {
  return {
    key: String(payload.key || `${payload.phase || 'unknown'}:${payload.item_type || 'item'}:${payload.item_id || 'unknown'}`),
    phase: String(payload.phase || ''),
    item_type: String(payload.item_type || 'item'),
    item_id: String(payload.item_id || payload.shot_id || ''),
    item_name: String(payload.item_name || payload.label || 'Generation'),
    status: String(payload.status || 'generating'),
    progress: Number(payload.progress ?? 0),
    prompt_text:
      typeof payload.prompt_text === 'string' ? payload.prompt_text : undefined,
    stream_text:
      typeof payload.stream_text === 'string' ? payload.stream_text : undefined,
    output_url:
      typeof payload.output_url === 'string' ? payload.output_url : undefined,
    thumbnail_url:
      typeof payload.thumbnail_url === 'string' ? payload.thumbnail_url : undefined,
    metadata:
      payload.metadata && typeof payload.metadata === 'object'
        ? (payload.metadata as Record<string, unknown>)
        : undefined,
    started_at:
      typeof payload.started_at === 'string' ? payload.started_at : undefined,
    updated_at:
      typeof payload.updated_at === 'string' ? payload.updated_at : new Date().toISOString(),
    shot_id: typeof payload.shot_id === 'string' ? payload.shot_id : undefined,
    shot_index: Number.isFinite(Number(payload.shot_index)) ? Number(payload.shot_index) : undefined,
    total_shots: Number.isFinite(Number(payload.total_shots)) ? Number(payload.total_shots) : undefined,
    label: typeof payload.label === 'string' ? payload.label : undefined,
  }
}

export function usePipelineRealtime(
  projectId: string | undefined,
  statusSeed?: PipelineResponse
) {
  const [liveGenerations, setLiveGenerations] = useState<LiveGenerationContract[]>([])
  const [activityLog, setActivityLog] = useState<ActivityEntry[]>([])
  const [estimatedTimeRemaining, setEstimatedTimeRemaining] = useState(0)
  const [totalCost, setTotalCost] = useState(0)
  const [pipelineError, setPipelineError] = useState<string | null>(null)
  const [currentPhase, setCurrentPhase] = useState<string | null>(statusSeed?.current_phase || null)
  const [progress, setProgress] = useState(() => normalizePipelineProgress(statusSeed?.progress))
  const [checkpointRequired, setCheckpointRequired] = useState<string | null>(
    statusSeed?.checkpoint_required || null
  )
  const currentPhaseRef = useRef<string | null>(currentPhase)

  useEffect(() => {
    currentPhaseRef.current = currentPhase
  }, [currentPhase])

  const setCurrentPhaseIfChanged = useCallback((nextPhase: string | null) => {
    setCurrentPhase((current) => (current === nextPhase ? current : nextPhase))
  }, [])

  const setProgressIfChanged = useCallback((nextProgress: number) => {
    setProgress((current) => (current === nextProgress ? current : nextProgress))
  }, [])

  const setCheckpointRequiredIfChanged = useCallback((nextPhase: string | null) => {
    setCheckpointRequired((current) => (current === nextPhase ? current : nextPhase))
  }, [])

  const setPipelineErrorIfChanged = useCallback((nextError: string | null) => {
    setPipelineError((current) => (current === nextError ? current : nextError))
  }, [])

  const setEstimatedTimeRemainingIfChanged = useCallback((nextSeconds: number) => {
    setEstimatedTimeRemaining((current) => (current === nextSeconds ? current : nextSeconds))
  }, [])

  const setTotalCostIfChanged = useCallback((nextTotalCost: number) => {
    setTotalCost((current) => (current === nextTotalCost ? current : nextTotalCost))
  }, [])

  const clearTransientRealtimeState = useCallback(() => {
    setLiveGenerations([])
    setCheckpointRequiredIfChanged(null)
    setPipelineErrorIfChanged(null)
    setEstimatedTimeRemainingIfChanged(0)
  }, [
    setCheckpointRequiredIfChanged,
    setEstimatedTimeRemainingIfChanged,
    setPipelineErrorIfChanged,
  ])

  useEffect(() => {
    if (!statusSeed) return

    setCurrentPhaseIfChanged(statusSeed.current_phase || null)
    setProgressIfChanged(normalizePipelineProgress(statusSeed.progress))
    setCheckpointRequiredIfChanged(
      statusSeed.status === PipelineStatus.CHECKPOINT
        ? statusSeed.checkpoint_required || statusSeed.current_phase || null
        : statusSeed.checkpoint_required || null
    )
    setPipelineErrorIfChanged(statusSeed.error_message || null)

    if (Array.isArray(statusSeed.live_generations) && statusSeed.live_generations.length > 0) {
      setLiveGenerations((current) => mergeLiveGenerations(current, statusSeed.live_generations || []))
    } else if (shouldClearLiveGenerationsFromSeed(statusSeed)) {
      setLiveGenerations([])
    }

    if (isTerminalPipelineStatus(statusSeed.status) || isBoundaryPipelineStatus(statusSeed.status)) {
      setEstimatedTimeRemainingIfChanged(0)
    }

    if (
      statusSeed.status === PipelineStatus.COMPLETED ||
      isBoundaryPipelineStatus(statusSeed.status)
    ) {
      setPipelineErrorIfChanged(null)
    }
  }, [
    clearTransientRealtimeState,
    setEstimatedTimeRemainingIfChanged,
    setCheckpointRequiredIfChanged,
    setCurrentPhaseIfChanged,
    setPipelineErrorIfChanged,
    setProgressIfChanged,
    statusSeed,
  ])

  const upsertLiveGeneration = useCallback((item: LiveGenerationContract) => {
    setLiveGenerations((current) => mergeLiveGenerations(current, [item]))
  }, [])

  const pushActivity = useCallback((entry: ActivityEntry) => {
    setActivityLog((current) => [entry, ...current].slice(0, 100))
  }, [])

  useEffect(() => {
    if (!projectId) return

    websocketService.connect(projectId)

    const safeHandler = <T extends unknown[]>(fn: (...args: T) => void) => {
      return (...args: T) => {
        try {
          fn(...args)
        } catch (error) {
          console.error('[usePipelineRealtime] Handler error:', error)
        }
      }
    }

    const unsubscribers = [
      websocketService.subscribe('pipeline_phase_changed', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const nextPhase = String(data.phase || data.current_phase || '') || null
        setCurrentPhaseIfChanged(nextPhase)
        setCheckpointRequiredIfChanged(null)
        setPipelineErrorIfChanged(null)
      })),
      websocketService.subscribe('phase_changed', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const nextPhase = String(data.phase || data.current_phase || '') || null
        setCurrentPhaseIfChanged(nextPhase)
        setCheckpointRequiredIfChanged(null)
        setPipelineErrorIfChanged(null)
      })),
      websocketService.subscribe('pipeline_progress', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        setProgressIfChanged(normalizePipelineProgress(data.overall_progress ?? data.progress ?? 0))
      })),
      websocketService.subscribe('checkpoint_reached', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        setCheckpointRequiredIfChanged(
          String(data.phase || currentPhaseRef.current || '') || null
        )
      })),
      websocketService.subscribe('pipeline_complete', safeHandler(() => {
        clearTransientRealtimeState()
        setProgressIfChanged(100)
        pushActivity(toActivityEntry('success', 'Pipeline completed'))
      })),
      websocketService.subscribe('pipeline_error', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const errorMessage = String(data.error || 'Pipeline failed unexpectedly')
        setLiveGenerations([])
        setCheckpointRequiredIfChanged(null)
        setPipelineErrorIfChanged(errorMessage)
        setEstimatedTimeRemainingIfChanged(0)
        pushActivity(toActivityEntry('error', errorMessage, data))
      })),
      websocketService.subscribe('time_estimate', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        setEstimatedTimeRemainingIfChanged(Number(data.estimated_seconds ?? 0))
      })),
      websocketService.subscribe('cost_updated', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        setTotalCostIfChanged(Number(data.total_cost ?? 0))
      })),
      websocketService.subscribe('shot_generation_started', safeHandler((payload) => {
        const item = normalizeLiveGeneration(payload as Record<string, unknown>)
        upsertLiveGeneration(item)
      })),
      websocketService.subscribe('phase_item_progress', safeHandler((payload) => {
        const item = normalizeLiveGeneration(payload as Record<string, unknown>)
        upsertLiveGeneration(item)
      })),
      websocketService.subscribe('processing_log', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const type: ActivityEntry['type'] =
          String(data.level || 'info') === 'error'
            ? 'error'
            : String(data.level || 'info') === 'warning'
              ? 'warning'
              : 'info'
        pushActivity(
          toActivityEntry(type, String(data.message || 'Processing update'), data)
        )
      })),
      websocketService.subscribe('asset_qc_result', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const assetId = String(data.asset_id || '')
        const passed = data.passed !== false
        pushActivity(
          toActivityEntry(
            passed ? 'success' : 'warning',
            passed ? `Asset ${assetId} passed QC` : `Asset ${assetId} failed QC`,
            data
          )
        )
      })),
      websocketService.subscribe('shot_failed', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const item = normalizeLiveGeneration({
          ...data,
          phase: data.phase || currentPhaseRef.current || 'video_generation',
          item_type: 'video',
          item_id: data.shot_id || data.item_id || '',
          item_name: data.label || data.item_name || 'Shot failed',
          status: 'failed',
          stream_text: data.error || 'Shot generation failed',
        })
        upsertLiveGeneration(item)
        pushActivity(
          toActivityEntry('error', String(data.error || 'Shot generation failed'), data)
        )
      })),

      // --- Staged execution events ---
      websocketService.subscribe('stage_complete', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const completed = String(data.completed_stage || data.completed || data.stage || '')
        const next = (data.next_stage || data.next) ? String(data.next_stage || data.next) : null
        const canContinue = data.can_continue === true

        clearTransientRealtimeState()

        if (completed) {
          usePipelineStore.getState().addCompletedStage(completed)
          if (next) {
            usePipelineStore.getState().setCurrentStage(next)
          }
          usePipelineChatStore.getState().addStageComplete({ completed, next, canContinue })
          pushActivity(toActivityEntry('success', `Stage '${completed}' completed`, data))
        }
      })),

      websocketService.subscribe('scope_reached', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const completed = String(data.completed_stage || data.completed || data.stage || '')
        const next = (data.next_stage || data.next) ? String(data.next_stage || data.next) : null
        const canContinue = data.can_continue === true

        clearTransientRealtimeState()

        if (completed) {
          usePipelineStore.getState().addCompletedStage(completed)
          usePipelineChatStore.getState().addStageComplete({ completed, next, canContinue })
          pushActivity(toActivityEntry('info', `Scope reached at '${completed}'`, data))
        }
      })),

      websocketService.subscribe('artifact_upsert', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const artifactId = String(data.artifact_id || data.id || `artifact-${Date.now()}`)
        const phase = String(data.phase || currentPhaseRef.current || '')
        const content = resolveArtifactTextContent(data)

        usePipelineChatStore.getState().upsertTextStreamEntry({
          artifactId,
          phase,
          content,
          timestamp: new Date().toISOString(),
        })
      })),

      websocketService.subscribe('artifact_delta', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const artifactId = String(data.artifact_id || data.id || '')
        const delta = String(data.delta || data.content || '')

        if (artifactId && delta) {
          usePipelineChatStore.getState().appendDelta(artifactId, delta)
        }
      })),

      websocketService.subscribe('artifact_complete', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const artifactId = String(data.artifact_id || data.id || '')

        if (artifactId) {
          usePipelineChatStore.getState().completeStream(artifactId)
        }
      })),

      websocketService.subscribe('media_generation_started', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const itemId = String(data.item_id || data.id || `media-${Date.now()}`)
        const phase = String(data.phase || currentPhaseRef.current || '')
        const label = String(data.label || data.item_name || 'Generating media...')

        usePipelineChatStore.getState().addEntry({
          id: `skeleton-${itemId}-${Date.now()}`,
          type: 'image_skeleton',
          phase,
          content: label,
          isStreaming: true,
          artifactId: itemId,
          timestamp: new Date().toISOString(),
        })
      })),

      websocketService.subscribe('media_generation_complete', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const itemId = String(data.item_id || data.id || '')
        const imageUrl = String(data.output_url || data.url || data.image_url || '')

        if (itemId && imageUrl) {
          usePipelineChatStore.getState().replaceSkeletonWithImage(itemId, imageUrl)
        }
      })),

      websocketService.subscribe('pipeline_chat_message', safeHandler((payload) => {
        const data = payload as Record<string, unknown>
        const phase = String(data.phase || currentPhaseRef.current || '')
        const content = String(data.content || data.message || data.text || '')

        if (content) {
          usePipelineChatStore.getState().addEntry({
            id: `chat-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
            type: 'text_stream',
            phase,
            content,
            isStreaming: false,
            timestamp: new Date().toISOString(),
          })
        }
      })),
    ]

    return () => {
      unsubscribers.forEach((unsubscribe) => unsubscribe())
      websocketService.disconnect()
    }
  }, [
    clearTransientRealtimeState,
    projectId,
    pushActivity,
    setCheckpointRequiredIfChanged,
    setCurrentPhaseIfChanged,
    setEstimatedTimeRemainingIfChanged,
    setPipelineErrorIfChanged,
    setProgressIfChanged,
    setTotalCostIfChanged,
    upsertLiveGeneration,
  ])

  const currentOperation = useMemo<CurrentOperation | null>(() => {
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
  }, [liveGenerations])

  const shotProgress = useMemo<Record<string, ShotProgress>>(() => {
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
  }, [liveGenerations])

  return {
    liveGenerations,
    activityLog,
    estimatedTimeRemaining,
    totalCost,
    pipelineError,
    currentPhase,
    progress,
    checkpointRequired,
    currentOperation,
    shotProgress,
    upsertLiveGeneration,
    setPipelineError,
  }
}
