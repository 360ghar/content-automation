import { useCallback, useEffect, useMemo, useReducer, useRef } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { WebSocketEventType } from '@madnis-media/shared'
import { websocketService } from '../../../services/websocketService.ts'
import type {
  AssetDetails,
  ArtifactInspectorSelection,
  LiveGeneration,
  ProjectDetails,
  PromptDetails,
  ShotDetails,
} from '@madnis-media/contracts'
import { projectDetailsService } from '../api/projectDetailsService.ts'
import {
  createProjectDetailsRealtimeState,
  projectDetailsRealtimeReducer,
} from '../model/projectDetailsRealtime.ts'
import {
  createProjectDetailsDeltaBuffer,
  flushProjectDetailsDeltaBuffer,
  queueProjectDetailsArtifactDelta,
} from '../model/projectDetailsRealtimeBuffer.ts'
import { toProjectDetailsLiveGeneration } from '../lib/liveGenerationNormalization.ts'

const PROJECT_DETAILS_ACTIVE_PHASES = new Set(['in_progress', 'running', 'checkpoint'])
const PROJECT_DETAILS_ACTIVE_ASSET_STATUSES = new Set(['generating', 'processing', 'regenerating'])
const PROJECT_DETAILS_ACTIVE_SHOT_STATUSES = new Set(['generating'])

// Reference-counted WebSocket connection tracking per project.
// Only disconnects when the last subscriber unmounts.
const wsSubscriberCountByProject = new Map<string, number>()

const EMPTY_PROJECT_DETAILS_LIVE_PACKET = {
  currentPhase: null,
  overallProgress: 0,
  liveGenerations: [],
  artifacts: [],
}

/**
 * Hook to fetch complete project details
 */
export function useProjectDetails(projectId: string | undefined) {
  const queryClient = useQueryClient()
  const [realtimeState, dispatch] = useReducer(
    projectDetailsRealtimeReducer,
    createProjectDetailsRealtimeState(EMPTY_PROJECT_DETAILS_LIVE_PACKET)
  )
  const deltaBufferRef = useRef(createProjectDetailsDeltaBuffer())
  const deltaFlushTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    dispatch({
      type: 'reset',
      livePacket: EMPTY_PROJECT_DETAILS_LIVE_PACKET,
    })
  }, [projectId])

  const query = useQuery<ProjectDetails>({
    queryKey: ['details', 'project', projectId],
    queryFn: () => projectDetailsService.getProjectDetails(projectId!),
    enabled: !!projectId,
    staleTime: 30 * 1000, // 30 seconds
    refetchInterval: (query) => {
      const data = query.state.data
      if (!data) {
        return false
      }

      // Poll while the pipeline has an active current phase (covers ideation/script phases
      // that don't produce assets or shots yet).
      if (data.livePacket?.currentPhase) {
        return 5000
      }

      if (data.assets.some((asset) => PROJECT_DETAILS_ACTIVE_ASSET_STATUSES.has(asset.status))) {
        return 5000
      }

      if (data.shots.some((shot) => PROJECT_DETAILS_ACTIVE_SHOT_STATUSES.has(shot.status))) {
        return 5000
      }

      if (data.phases.some((phase) => PROJECT_DETAILS_ACTIVE_PHASES.has(phase.status))) {
        return 5000
      }

      return false
    },
  })

  useEffect(() => {
    if (!query.data) return
    dispatch({
      type: 'hydrate',
      livePacket: query.data.livePacket,
    })
  }, [query.data])

  useEffect(() => {
    if (!projectId) return

    let refreshTimer: ReturnType<typeof setTimeout> | null = null
    const scheduleRefresh = (delayMs = 350) => {
      if (refreshTimer !== null) return
      refreshTimer = setTimeout(() => {
        refreshTimer = null
        void queryClient.invalidateQueries({ queryKey: ['details', 'project', projectId] })
      }, delayMs)
    }

    const flushBufferedArtifactDeltas = () => {
      if (deltaFlushTimerRef.current !== null) {
        clearTimeout(deltaFlushTimerRef.current)
        deltaFlushTimerRef.current = null
      }

      const flushed = flushProjectDetailsDeltaBuffer(deltaBufferRef.current)
      deltaBufferRef.current = flushed.buffer
      flushed.actions.forEach((action) => dispatch(action))
    }

    const scheduleArtifactDeltaFlush = (delayMs = 100) => {
      if (deltaFlushTimerRef.current !== null) return
      deltaFlushTimerRef.current = setTimeout(() => {
        flushBufferedArtifactDeltas()
      }, delayMs)
    }

    const prevCount = wsSubscriberCountByProject.get(projectId) ?? 0
    wsSubscriberCountByProject.set(projectId, prevCount + 1)
    websocketService.connect(projectId)
    const unsubscribers = [
      websocketService.subscribe('connection_ack', () => {
        scheduleRefresh(100)
      }),
      websocketService.subscribe(WebSocketEventType.PIPELINE_PHASE_CHANGED, (payload) => {
        const data = payload as Record<string, unknown>
        dispatch({
          type: 'phase_changed',
          phase: String(data.phase || data.current_phase || ''),
        })
      }),
      websocketService.subscribe(WebSocketEventType.PHASE_CHANGED, (payload) => {
        const data = payload as Record<string, unknown>
        dispatch({
          type: 'phase_changed',
          phase: String(data.phase || data.current_phase || ''),
        })
      }),
      websocketService.subscribe(WebSocketEventType.PIPELINE_PROGRESS, (payload) => {
        const data = payload as Record<string, unknown>
        const raw = Number(data.overall_progress ?? data.progress ?? 0)
        dispatch({
          type: 'progress_changed',
          progress: raw > 0 && raw < 1 ? raw * 100 : raw,
        })
      }),
      websocketService.subscribe(WebSocketEventType.PHASE_ITEM_PROGRESS, (payload) => {
        dispatch({
          type: 'live_generation',
          generation: toProjectDetailsLiveGeneration(payload as Record<string, unknown>) as LiveGeneration,
        })
      }),
      websocketService.subscribe(WebSocketEventType.SHOT_GENERATION_STARTED, (payload) => {
        dispatch({
          type: 'live_generation',
          generation: toProjectDetailsLiveGeneration(payload as Record<string, unknown>) as LiveGeneration,
        })
      }),
      websocketService.subscribe(WebSocketEventType.ARTIFACT_UPSERT, (payload) => {
        dispatch({
          type: 'artifact_upsert',
          artifact: projectDetailsService.transformProjectArtifact(
            payload as Record<string, unknown>
          ),
        })
      }),
      websocketService.subscribe(WebSocketEventType.ARTIFACT_DELTA, (payload) => {
        const data = payload as Record<string, unknown>
        const artifactId = String(data.artifact_id || data.artifactId || '')
        const delta = String(data.delta || data.chunk || '')
        if (!artifactId || !delta) return

        deltaBufferRef.current = queueProjectDetailsArtifactDelta(deltaBufferRef.current, {
          artifactId,
          delta,
          updatedAt:
            typeof data.updated_at === 'string'
              ? data.updated_at
              : typeof data.updatedAt === 'string'
                ? data.updatedAt
                : undefined,
        })
        scheduleArtifactDeltaFlush()
      }),
      websocketService.subscribe(WebSocketEventType.ARTIFACT_COMPLETE, (payload) => {
        flushBufferedArtifactDeltas()
        dispatch({
          type: 'artifact_complete',
          artifact: projectDetailsService.transformProjectArtifact(
            payload as Record<string, unknown>
          ),
        })
        scheduleRefresh(100)
      }),
      websocketService.subscribe(WebSocketEventType.CHECKPOINT_REACHED, () => {
        scheduleRefresh(150)
      }),
      websocketService.subscribe(WebSocketEventType.ASSET_GENERATED, () => {
        scheduleRefresh(150)
      }),
      websocketService.subscribe(WebSocketEventType.SHOT_VIDEO_COMPLETE, () => {
        scheduleRefresh(150)
      }),
      websocketService.subscribe(WebSocketEventType.PIPELINE_COMPLETE, () => {
        dispatch({ type: 'progress_changed', progress: 100 })
        scheduleRefresh(100)
      }),
      websocketService.subscribe(WebSocketEventType.SHOT_FAILED, () => {
        scheduleRefresh(100)
      }),
      websocketService.subscribe(WebSocketEventType.PIPELINE_ERROR, () => {
        scheduleRefresh(100)
      }),
    ]

    return () => {
      // Unsubscribe first to prevent new timers from being scheduled
      unsubscribers.forEach((unsubscribe) => unsubscribe())
      flushBufferedArtifactDeltas()
      // Defensive: clear timer again in case flush scheduled a new one
      if (deltaFlushTimerRef.current !== null) {
        clearTimeout(deltaFlushTimerRef.current)
        deltaFlushTimerRef.current = null
      }
      if (refreshTimer !== null) {
        clearTimeout(refreshTimer)
      }
      const count = (wsSubscriberCountByProject.get(projectId) ?? 1) - 1
      if (count <= 0) {
        wsSubscriberCountByProject.delete(projectId)
        websocketService.disconnect()
      } else {
        wsSubscriberCountByProject.set(projectId, count)
      }
    }
  }, [projectId, queryClient])

  const data = useMemo(() => {
    if (!query.data) {
      return undefined
    }

    return {
      ...query.data,
      livePacket: realtimeState.livePacket,
    }
  }, [query.data, realtimeState.livePacket])

  const selectInspectorItem = useCallback((selection: ArtifactInspectorSelection) => {
    dispatch({ type: 'select', selection })
  }, [])

  const resumeInspectorAutoFollow = useCallback(() => {
    dispatch({ type: 'resume_auto_follow' })
  }, [])

  return {
    ...query,
    data,
    inspectorSelection: realtimeState.selection,
    isInspectorPinned: realtimeState.isSelectionPinned,
    selectInspectorItem,
    resumeInspectorAutoFollow,
  }
}

/**
 * Hook to fetch detailed information for a specific asset
 */
export function useAssetDetails(
  projectId: string | undefined,
  assetId: string | undefined
) {
  return useQuery<AssetDetails>({
    queryKey: ['details', 'asset', projectId, assetId],
    queryFn: () => projectDetailsService.getAssetDetails(projectId!, assetId!),
    enabled: !!projectId && !!assetId,
    staleTime: 60 * 1000, // 1 minute
  })
}

/**
 * Hook to fetch detailed information for a specific shot
 */
export function useShotDetails(
  projectId: string | undefined,
  shotId: string | undefined
) {
  return useQuery<ShotDetails>({
    queryKey: ['details', 'shot', projectId, shotId],
    queryFn: () => projectDetailsService.getShotDetails(projectId!, shotId!),
    enabled: !!projectId && !!shotId,
    staleTime: 60 * 1000, // 1 minute
  })
}

/**
 * Hook to fetch the details and evolution of a prompt
 */
export function usePromptDetails(
  projectId: string | undefined,
  promptId: string | undefined
) {
  return useQuery<PromptDetails>({
    queryKey: ['details', 'prompt', projectId, promptId],
    queryFn: () => projectDetailsService.getPromptDetails(projectId!, promptId!),
    enabled: !!projectId && !!promptId,
    staleTime: 5 * 60 * 1000, // 5 minutes
  })
}

/**
 * Hook to fetch details for multiple assets at once
 */
export function useAssetsDetails(
  projectId: string | undefined,
  assetIds: string[]
) {
  return useQuery<AssetDetails[]>({
    queryKey: ['details', 'assets', projectId, assetIds],
    queryFn: async () => {
      if (!projectId || assetIds.length === 0) return []
      const details = await Promise.all(
        assetIds.map(id => projectDetailsService.getAssetDetails(projectId, id))
      )
      return details
    },
    enabled: !!projectId && assetIds.length > 0,
    staleTime: 60 * 1000,
  })
}

/**
 * Hook to prefetch details data (useful for navigation)
 */
export function usePrefetchDetails() {
  return {
    prefetchProjectDetails: (projectId: string) => {
      // This will be used with queryClient.prefetchQuery
      return ['details', 'project', projectId] as const
    },
    prefetchAssetDetails: (projectId: string, assetId: string) => {
      return ['details', 'asset', projectId, assetId] as const
    },
    prefetchShotDetails: (projectId: string, shotId: string) => {
      return ['details', 'shot', projectId, shotId] as const
    },
  }
}
