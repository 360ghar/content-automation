import { useEffect, useRef } from 'react'
import { websocketService } from '@/services/websocketService'
import type { LiveGenerationContract, PipelineResponse } from '@/services/pipelineService'
import type { ActivityEntry, PipelinePhase } from '@/types'
import { usePipelineStore } from '@/stores/pipelineStore'
import { resolveArtifactTextContent, usePipelineChatStore } from '@/stores/pipelineChatStore'
import { toPipelineLiveGeneration } from '@/features/pipeline/lib/liveGenerationNormalization'
import { generateId } from '@/lib/utils'
import { PIPELINE_PHASE_ORDER, WebSocketEventType } from '@madnis-media/shared'

const VALID_PHASES = new Set<string>(PIPELINE_PHASE_ORDER)

// Reference-counted WebSocket connection tracking per project.
// Only disconnects when the last subscriber unmounts.
const wsSubscriberCountByProject = new Map<string, number>()

function toPhaseOrNull(value: unknown): PipelinePhase | null {
  const str = typeof value === 'string' ? value : ''
  return VALID_PHASES.has(str) ? (str as PipelinePhase) : null
}

function toActivityEntry(
  type: ActivityEntry['type'],
  message: string,
  details?: Record<string, unknown>
): Omit<ActivityEntry, 'id' | 'timestamp'> {
  return {
    type,
    message,
    details,
  }
}

export function usePipelineRealtime(
  projectId: string | undefined,
  statusSeed?: PipelineResponse
) {
  const realtime = usePipelineStore((state) => ({
    liveGenerations: state.liveGenerations,
    activityLog: state.activityLog,
    estimatedTimeRemaining: state.estimatedTime,
    totalCost: state.cost,
    pipelineError: state.error,
    currentPhase: state.currentPhase,
    progress: state.progress,
    checkpointRequired: state.checkpointRequired,
    currentOperation: state.currentOperation,
    shotProgress: state.shotProgress,
  }))
  const applyStatusSeed = usePipelineStore((state) => state.applyStatusSeed)
  const upsertLiveGeneration = usePipelineStore((state) => state.upsertLiveGeneration)
  const setPipelineError = usePipelineStore((state) => state.setError)
  const currentPhaseRef = useRef<string | null>(
    realtime.currentPhase ?? usePipelineStore.getState().currentPhase ?? null
  )

  useEffect(() => {
    currentPhaseRef.current = realtime.currentPhase
  }, [realtime.currentPhase])

  useEffect(() => {
    applyStatusSeed(statusSeed)
  }, [applyStatusSeed, statusSeed])

  useEffect(() => {
    if (!projectId) return

    const prevCount = wsSubscriberCountByProject.get(projectId) ?? 0
    wsSubscriberCountByProject.set(projectId, prevCount + 1)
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
      websocketService.subscribe(
        WebSocketEventType.PIPELINE_PHASE_CHANGED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const nextPhase = toPhaseOrNull(data.phase || data.current_phase)
          usePipelineStore.setState({
            currentPhase: nextPhase,
            checkpointRequired: null,
            error: null,
          })
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PHASE_CHANGED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const nextPhase = toPhaseOrNull(data.phase || data.current_phase)
          usePipelineStore.setState({
            currentPhase: nextPhase,
            checkpointRequired: null,
            error: null,
          })
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PIPELINE_PROGRESS,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const rawProgress = Number(data.overall_progress ?? data.progress ?? 0)
          usePipelineStore.getState().onProgressUpdate(
            rawProgress > 0 && rawProgress < 1 ? rawProgress * 100 : rawProgress
          )
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.CHECKPOINT_REACHED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          usePipelineStore
            .getState()
            .setCheckpointRequired(String(data.phase || currentPhaseRef.current || '') || null)
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PIPELINE_COMPLETE,
        safeHandler(() => {
          const store = usePipelineStore.getState()
          store.clearRealtimeTransientState()
          store.setProgress(100)
          store.addActivity(toActivityEntry('success', 'Pipeline completed'))
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PIPELINE_ERROR,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const errorMessage = String(data.error || 'Pipeline failed unexpectedly')
          const store = usePipelineStore.getState()
          store.clearRealtimeTransientState()
          store.setError(errorMessage)
          store.addActivity(toActivityEntry('error', errorMessage, data))
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.TIME_ESTIMATE,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          usePipelineStore
            .getState()
            .onTimeEstimateUpdated(Number(data.estimated_seconds ?? 0))
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.COST_UPDATED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          usePipelineStore.getState().onCostUpdated(Number(data.total_cost ?? 0))
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.SHOT_GENERATION_STARTED,
        safeHandler((payload) => {
          usePipelineStore.getState().upsertLiveGeneration(
            toPipelineLiveGeneration(payload as Record<string, unknown>) as LiveGenerationContract
          )
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PHASE_ITEM_PROGRESS,
        safeHandler((payload) => {
          usePipelineStore.getState().upsertLiveGeneration(
            toPipelineLiveGeneration(payload as Record<string, unknown>) as LiveGenerationContract
          )
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PROCESSING_LOG,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const type: ActivityEntry['type'] =
            String(data.level || 'info') === 'error'
              ? 'error'
              : String(data.level || 'info') === 'warning'
                ? 'warning'
                : 'info'
          usePipelineStore
            .getState()
            .addActivity(toActivityEntry(type, String(data.message || 'Processing update'), data))
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.ASSET_QC_RESULT,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const assetId = String(data.asset_id || '')
          const passed = data.passed !== false
          usePipelineStore.getState().addActivity(
            toActivityEntry(
              passed ? 'success' : 'warning',
              passed ? `Asset ${assetId} passed QC` : `Asset ${assetId} failed QC`,
              data
            )
          )
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.SHOT_FAILED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          usePipelineStore.getState().upsertLiveGeneration(
            toPipelineLiveGeneration({
              ...data,
              phase: data.phase || currentPhaseRef.current || 'video_generation',
              item_type: 'video',
              item_id: data.shot_id || data.item_id || '',
              item_name: data.label || data.item_name || 'Shot failed',
              status: 'failed',
              stream_text: data.error || 'Shot generation failed',
            }) as LiveGenerationContract
          )
          usePipelineStore
            .getState()
            .addActivity(
              toActivityEntry('error', String(data.error || 'Shot generation failed'), data)
            )
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.STAGE_COMPLETE,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const completed = String(data.completed_stage || data.completed || data.stage || '')
          const next = (data.next_stage || data.next)
            ? String(data.next_stage || data.next)
            : null
          const canContinue = data.can_continue === true
          const store = usePipelineStore.getState()

          store.clearRealtimeTransientState()
          if (canContinue && completed) {
            store.setCheckpointRequired(String(completed))
          }
          if (completed) {
            store.addCompletedStage(completed)
            if (next) {
              store.setCurrentStage(next)
            }
            usePipelineChatStore.getState().addStageComplete({ completed, next, canContinue })
            store.addActivity(
              toActivityEntry('success', `Stage '${completed}' completed`, data)
            )
          }
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.SCOPE_REACHED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const completed = String(data.completed_stage || data.completed || data.stage || '')
          const next = (data.next_stage || data.next)
            ? String(data.next_stage || data.next)
            : null
          const canContinue = data.can_continue === true
          const store = usePipelineStore.getState()

          store.clearRealtimeTransientState()
          if (canContinue && completed) {
            store.setCheckpointRequired(String(completed))
          }
          if (completed) {
            store.addCompletedStage(completed)
            usePipelineChatStore.getState().addStageComplete({ completed, next, canContinue })
            store.addActivity(toActivityEntry('info', `Scope reached at '${completed}'`, data))
          }
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.ARTIFACT_UPSERT,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const artifactId = String(data.artifact_id || data.id || `artifact-${crypto.randomUUID()}`)
          const phase = String(data.phase || currentPhaseRef.current || '')
          const content = resolveArtifactTextContent(data)

          usePipelineChatStore.getState().upsertTextStreamEntry({
            artifactId,
            phase,
            content,
            timestamp: new Date().toISOString(),
          })
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.ARTIFACT_DELTA,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const artifactId = String(data.artifact_id || data.id || '')
          const delta = String(data.delta || data.content || '')

          if (artifactId && delta) {
            usePipelineChatStore.getState().appendDelta(artifactId, delta)
          }
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.ARTIFACT_COMPLETE,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const artifactId = String(data.artifact_id || data.id || '')

          if (artifactId) {
            usePipelineChatStore.getState().completeStream(artifactId)
          }
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.MEDIA_GENERATION_STARTED,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const itemId = String(data.item_id || data.id || `media-${crypto.randomUUID()}`)
          const phase = String(data.phase || currentPhaseRef.current || '')
          const label = String(data.label || data.item_name || 'Generating media...')

          usePipelineChatStore.getState().addEntry({
            id: `skeleton-${itemId}-${crypto.randomUUID()}`,
            type: 'image_skeleton',
            phase,
            content: label,
            isStreaming: true,
            artifactId: itemId,
            timestamp: new Date().toISOString(),
          })
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.MEDIA_GENERATION_COMPLETE,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const itemId = String(data.item_id || data.id || '')
          const imageUrl = String(data.output_url || data.url || data.image_url || '')

          if (itemId && imageUrl) {
            usePipelineChatStore.getState().replaceSkeletonWithImage(itemId, imageUrl)
          }
        })
      ),
      websocketService.subscribe(
        WebSocketEventType.PIPELINE_CHAT_MESSAGE,
        safeHandler((payload) => {
          const data = payload as Record<string, unknown>
          const phase = String(data.phase || currentPhaseRef.current || '')
          const content = String(data.content || data.message || data.text || '')

          if (content) {
            usePipelineChatStore.getState().addEntry({
              id: generateId('chat'),
              type: 'text_stream',
              phase,
              content,
              isStreaming: false,
              timestamp: new Date().toISOString(),
            })
          }
        })
      ),
    ]

    return () => {
      unsubscribers.forEach((unsubscribe) => unsubscribe())
      const count = (wsSubscriberCountByProject.get(projectId) ?? 0) - 1
      if (count <= 0) {
        wsSubscriberCountByProject.delete(projectId)
        websocketService.disconnect()
      } else {
        wsSubscriberCountByProject.set(projectId, count)
      }
    }
  }, [projectId])

  return {
    ...realtime,
    upsertLiveGeneration,
    setPipelineError,
  }
}
