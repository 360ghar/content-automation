import { useCallback, useEffect, useMemo, useReducer } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { projectDetailsService } from '../services/projectDetailsService'
import { websocketService } from '../services/websocketService'
import type {
  AssetDetails,
  ArtifactInspectorSelection,
  LiveGeneration,
  ProjectDetails,
  PromptDetails,
  ShotDetails,
} from '../components/pipeline/types'
import {
  createProjectDetailsRealtimeState,
  projectDetailsRealtimeReducer,
} from '../pages/projectDetailsRealtime.ts'

const PROJECT_DETAILS_ACTIVE_PHASES = new Set(['in_progress', 'running', 'checkpoint'])
const PROJECT_DETAILS_ACTIVE_ASSET_STATUSES = new Set(['generating', 'processing', 'regenerating'])
const PROJECT_DETAILS_ACTIVE_SHOT_STATUSES = new Set(['generating'])

const EMPTY_PROJECT_DETAILS_LIVE_PACKET = {
  currentPhase: null,
  overallProgress: 0,
  liveGenerations: [],
  artifacts: [],
}

function normalizeLiveGeneration(payload: Record<string, unknown>): LiveGeneration {
  return {
    key: String(payload.key || `${payload.phase || 'unknown'}:${payload.item_type || 'item'}:${payload.item_id || 'unknown'}`),
    phase: String(payload.phase || ''),
    itemType: String(payload.item_type || payload.itemType || 'item'),
    itemId: String(payload.item_id || payload.itemId || ''),
    itemName: String(payload.item_name || payload.itemName || payload.label || 'Generation'),
    status: String(payload.status || 'pending'),
    progress: Number(payload.progress ?? 0),
    promptText:
      typeof payload.prompt_text === 'string'
        ? payload.prompt_text
        : typeof payload.promptText === 'string'
          ? payload.promptText
          : undefined,
    streamText:
      typeof payload.stream_text === 'string'
        ? payload.stream_text
        : typeof payload.streamText === 'string'
          ? payload.streamText
          : undefined,
    outputUrl:
      typeof payload.output_url === 'string'
        ? payload.output_url
        : typeof payload.outputUrl === 'string'
          ? payload.outputUrl
          : undefined,
    thumbnailUrl:
      typeof payload.thumbnail_url === 'string'
        ? payload.thumbnail_url
        : typeof payload.thumbnailUrl === 'string'
          ? payload.thumbnailUrl
          : undefined,
    metadata:
      payload.metadata && typeof payload.metadata === 'object'
        ? (payload.metadata as Record<string, unknown>)
        : undefined,
    startedAt:
      typeof payload.started_at === 'string'
        ? payload.started_at
        : typeof payload.startedAt === 'string'
          ? payload.startedAt
          : undefined,
    updatedAt:
      typeof payload.updated_at === 'string'
        ? payload.updated_at
        : typeof payload.updatedAt === 'string'
          ? payload.updatedAt
          : new Date().toISOString(),
    shotId:
      typeof payload.shot_id === 'string'
        ? payload.shot_id
        : typeof payload.shotId === 'string'
          ? payload.shotId
          : undefined,
    shotIndex: Number.isFinite(Number(payload.shot_index ?? payload.shotIndex))
      ? Number(payload.shot_index ?? payload.shotIndex)
      : undefined,
    totalShots: Number.isFinite(Number(payload.total_shots ?? payload.totalShots))
      ? Number(payload.total_shots ?? payload.totalShots)
      : undefined,
    label: typeof payload.label === 'string' ? payload.label : undefined,
  }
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

    websocketService.connect(projectId)
    const unsubscribers = [
      websocketService.subscribe('connection_ack', () => {
        scheduleRefresh(100)
      }),
      websocketService.subscribe('pipeline_phase_changed', (payload) => {
        const data = payload as Record<string, unknown>
        dispatch({
          type: 'phase_changed',
          phase: String(data.phase || data.current_phase || ''),
        })
      }),
      websocketService.subscribe('phase_changed', (payload) => {
        const data = payload as Record<string, unknown>
        dispatch({
          type: 'phase_changed',
          phase: String(data.phase || data.current_phase || ''),
        })
      }),
      websocketService.subscribe('pipeline_progress', (payload) => {
        const data = payload as Record<string, unknown>
        const raw = Number(data.overall_progress ?? data.progress ?? 0)
        dispatch({
          type: 'progress_changed',
          progress: raw <= 1 ? raw * 100 : raw,
        })
      }),
      websocketService.subscribe('phase_item_progress', (payload) => {
        dispatch({
          type: 'live_generation',
          generation: normalizeLiveGeneration(payload as Record<string, unknown>),
        })
      }),
      websocketService.subscribe('shot_generation_started', (payload) => {
        dispatch({
          type: 'live_generation',
          generation: normalizeLiveGeneration(payload as Record<string, unknown>),
        })
      }),
      websocketService.subscribe('artifact_upsert', (payload) => {
        dispatch({
          type: 'artifact_upsert',
          artifact: projectDetailsService.transformProjectArtifact(
            payload as Record<string, unknown>
          ),
        })
      }),
      websocketService.subscribe('artifact_delta', (payload) => {
        const data = payload as Record<string, unknown>
        dispatch({
          type: 'artifact_delta',
          artifactId: String(data.artifact_id || data.artifactId || ''),
          delta: String(data.delta || data.chunk || ''),
          updatedAt:
            typeof data.updated_at === 'string'
              ? data.updated_at
              : typeof data.updatedAt === 'string'
                ? data.updatedAt
                : undefined,
        })
      }),
      websocketService.subscribe('artifact_complete', (payload) => {
        dispatch({
          type: 'artifact_complete',
          artifact: projectDetailsService.transformProjectArtifact(
            payload as Record<string, unknown>
          ),
        })
        scheduleRefresh(100)
      }),
      websocketService.subscribe('checkpoint_reached', () => {
        scheduleRefresh(150)
      }),
      websocketService.subscribe('asset_generated', () => {
        scheduleRefresh(150)
      }),
      websocketService.subscribe('shot_video_complete', () => {
        scheduleRefresh(150)
      }),
      websocketService.subscribe('pipeline_complete', () => {
        dispatch({ type: 'progress_changed', progress: 100 })
        scheduleRefresh(100)
      }),
      websocketService.subscribe('shot_failed', () => {
        scheduleRefresh(100)
      }),
      websocketService.subscribe('pipeline_error', () => {
        scheduleRefresh(100)
      }),
    ]

    return () => {
      if (refreshTimer !== null) {
        clearTimeout(refreshTimer)
      }
      unsubscribers.forEach((unsubscribe) => unsubscribe())
      websocketService.disconnect()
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
