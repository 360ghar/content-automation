import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Card } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { Tabs, TabsContent } from '../components/ui/Tabs'
import { Layout } from '../components/layout/Layout'
import { useProject, useDashboardData, useShots, useAssets, usePrompts, usePipelineRealtime } from '../hooks'
import { pipelineKeys } from '../hooks/usePipeline'
import { websocketService } from '../services/websocketService'
import { pipelineService, type LiveGenerationContract, type PromptContract } from '../services/pipelineService'
import { shotService } from '../services/shotService'
import { assetService } from '../services/assetService'
import { exportService } from '../services/exportService'
import { Download, FileSearch } from 'lucide-react'
import {
  ActionButtons,
  ActivityEvent,
  ActivityLogTab,
  AssetsTab,
  Asset,
  AudioTab,
  CurrentlyGenerating,
  Phase,
  PhaseTimeline,
  PipelineState,
  Prompt,
  PromptsTab,
  QuickStats,
  ReferencePreview,
  Shot,
  ShotDetailModal,
  ShotsTab,
} from '../components/pipeline'
import {
  AssetGalleryModal,
  BriefReviewModal,
  ScriptReviewModal,
  type CreativeBrief,
  type Script,
} from '../components/checkpoints'
import type { Asset as CheckpointAsset } from '../components/assets/AssetCard'
import { PipelinePhase, PipelineStatus } from '@madnis-media/shared'
import type { CharacterDefinition } from '../types'
import { toast } from '../stores/uiStore'
import {
  getCurrentPhaseDisplayStatus,
  getPipelinePhaseBadgeLabel,
  getPipelinePrimaryActionState,
  isPausedLikePipelineStatus,
} from './pipelineDashboardState'

const EMPTY_STATE: PipelineState = {
  projectId: '',
  projectName: 'Untitled Project',
  currentPhase: 0,
  totalCost: 0,
  elapsedTime: 0,
  estimatedTimeRemaining: 0,
  phases: [],
  shots: [],
  assets: [],
  audioTracks: [],
  activities: [],
  prompts: [],
  isPaused: false,
}

const PHASE_LABELS: Record<string, string> = {
  ideation: 'Ideation',
  script_generation: 'Script',
  asset_generation: 'Asset Generation',
  shot_prompt_building: 'Shot Prompts',
  frame_generation: 'Frame Generation',
  video_generation: 'Video Generation',
  audio_production: 'Audio Production',
  assembly_export: 'Assembly Export',
}

function mapPhaseStatus(status: string): Phase['status'] {
  if (status === 'running' || status === 'checkpoint') return 'in_progress'
  if (
    status === 'complete' ||
    status === 'completed' ||
    status === 'stage_complete' ||
    status === 'scope_reached'
  ) {
    return 'completed'
  }
  if (status === 'failed') return 'failed'
  return 'pending'
}

function mapShotStatus(status: string): Shot['status'] {
  if (status === 'completed' || status === 'complete') return 'complete'
  if (status === 'failed') return 'failed'
  if (status === 'generating' || status === 'running') return 'generating'
  return 'pending'
}

function mapAssetType(type: string): 'style_frame' | 'character_ref' | 'location_ref' | 'start_frame' {
  if (type.includes('character')) return 'character_ref'
  if (type.includes('location')) return 'location_ref'
  if (type.includes('start_frame') || type.includes('frame')) return 'start_frame'
  return 'style_frame'
}

function mapAssetStatus(status: string): Shot['status'] {
  if (status === 'approved' || status === 'complete' || status === 'completed') return 'complete'
  if (status === 'rejected' || status === 'failed') return 'failed'
  if (status === 'regenerating' || status === 'generating' || status === 'running') return 'generating'
  return 'pending'
}

function mapPromptStatus(prompt: PromptContract): Shot['status'] {
  if (prompt.generation_params?.regenerate_requested) return 'generating'
  if (prompt.generation_params?.qc_passed === false) return 'failed'
  return 'complete'
}

function mapPromptReferences(prompt: PromptContract): Prompt['references'] {
  const refs = prompt.references
  if (!refs || typeof refs !== 'object') return []

  const output: Prompt['references'] = []
  Object.values(refs).forEach((value) => {
    if (Array.isArray(value)) {
      value.forEach((item) => {
        if (!item || typeof item !== 'object') return
        const ref = item as Record<string, unknown>
        const thumbnail = String(ref.thumbnail || ref.url || '')
        if (!thumbnail) return
        output.push({
          thumbnail,
          weight: Number(ref.weight ?? 1),
        })
      })
      return
    }

    if (!value || typeof value !== 'object') return
    const ref = value as Record<string, unknown>
    const thumbnail = String(ref.thumbnail || ref.url || '')
    if (!thumbnail) return
    output.push({
      thumbnail,
      weight: Number(ref.weight ?? 1),
    })
  })

  return output
}

function clipText(value: unknown, limit = 260): string {
  const text = String(value || '').trim()
  if (text.length <= limit) return text
  return `${text.slice(0, limit - 1).trimEnd()}…`
}

function mapPromptKind(prompt: PromptContract): Prompt['type'] {
  if (prompt.prompt_type?.startsWith('audio_')) return 'audio'
  if (prompt.entity_type === 'shot') return 'shot'
  if (prompt.phase === 'shot_prompt_building' || prompt.phase === 'frame_generation' || prompt.phase === 'video_generation') {
    return 'shot'
  }
  return 'asset'
}

function mapLivePromptKind(item: LiveGenerationContract): Prompt['type'] {
  if (item.phase === 'audio_production' || item.item_type === 'audio') return 'audio'
  if (
    item.phase === 'shot_prompt_building' ||
    item.phase === 'frame_generation' ||
    item.phase === 'video_generation' ||
    item.item_type === 'shot_prompt'
  ) {
    return 'shot'
  }
  return 'asset'
}

function mapLiveStatus(status: string): Shot['status'] {
  if (status === 'failed') return 'failed'
  if (status === 'complete' || status === 'completed') return 'complete'
  if (status === 'checkpoint') return 'pending'
  return 'generating'
}

function mergeShotsWithLiveGenerations(
  baseShots: Shot[],
  liveGenerations: LiveGenerationContract[]
): Shot[] {
  const byId = new Map(baseShots.map((shot) => [shot.id, shot]))

  liveGenerations.forEach((item, index) => {
    const shotId = String(item.shot_id || item.item_id || '')
    if (!shotId) return
    if (
      item.phase !== 'shot_prompt_building' &&
      item.phase !== 'frame_generation' &&
      item.phase !== 'video_generation'
    ) {
      return
    }

    const existing = byId.get(shotId)
    const fallbackNumber = Number.isFinite(Number(item.shot_index))
      ? Number(item.shot_index) + 1
      : baseShots.length + index + 1
    const nextStatus =
      item.phase === 'video_generation'
        ? mapLiveStatus(item.status)
        : item.status === 'failed'
          ? 'failed'
          : existing?.status === 'complete'
            ? existing.status
            : 'generating'

    byId.set(shotId, {
      id: shotId,
      number: existing?.number || fallbackNumber,
      status: nextStatus,
      duration: existing?.duration,
      prompt: clipText(item.prompt_text || existing?.prompt || item.item_name || 'Generating shot'),
      motionDescription: clipText(item.stream_text || existing?.motionDescription || ''),
      thumbnail:
        existing?.thumbnail ||
        item.thumbnail_url ||
        (item.phase === 'frame_generation' ? item.output_url || undefined : undefined),
      videoUrl:
        existing?.videoUrl ||
        (item.phase === 'video_generation' ? item.output_url || undefined : undefined),
      frameUrl:
        existing?.frameUrl ||
        (item.phase === 'frame_generation'
          ? item.output_url || item.thumbnail_url || undefined
          : undefined),
      isPlaceholder: existing?.isPlaceholder ?? !existing,
      streamText: clipText(item.stream_text || item.prompt_text || ''),
    })
  })

  return Array.from(byId.values()).sort((left, right) => left.number - right.number)
}

function mergeAssetsWithLiveGenerations(
  baseAssets: Asset[],
  liveGenerations: LiveGenerationContract[]
): Asset[] {
  const byId = new Map(baseAssets.map((asset) => [asset.id, asset]))

  liveGenerations.forEach((item, index) => {
    if (item.phase !== 'asset_generation') return
    const assetId = String(item.item_id || item.key || `asset-${index}`)
    const rawType = String(item.item_type || '')
    const assetType: Asset['type'] =
      rawType.includes('character')
        ? 'character_ref'
        : rawType.includes('location')
          ? 'location_ref'
          : rawType.includes('frame')
            ? 'start_frame'
            : 'style_frame'

    const existing = byId.get(assetId)
    byId.set(assetId, {
      id: assetId,
      name: existing?.name || item.item_name || 'Generating asset',
      type: existing?.type || assetType,
      thumbnail: existing?.thumbnail || item.thumbnail_url || item.output_url || '',
      qcScore: existing?.qcScore,
      status: mapLiveStatus(item.status),
      prompt: clipText(item.prompt_text || existing?.prompt || item.item_name),
      isPlaceholder: existing?.isPlaceholder ?? !existing,
      streamText: clipText(item.stream_text || item.prompt_text || ''),
    })
  })

  return Array.from(byId.values())
}

function buildPromptFeed(
  prompts: PromptContract[],
  shots: Shot[],
  assets: Asset[],
  liveGenerations: LiveGenerationContract[]
): Prompt[] {
  const persistedPrompts: Prompt[] = prompts.map((prompt) => ({
    id: prompt.id,
    text: prompt.text,
    type: mapPromptKind(prompt),
    references: mapPromptReferences(prompt),
    status: mapPromptStatus(prompt),
    params: prompt.generation_params,
    qcScore:
      typeof prompt.generation_params?.qc_score === 'number'
        ? Number(prompt.generation_params.qc_score)
        : undefined,
    phase: prompt.phase || undefined,
    editable: prompt.editable ?? mapPromptKind(prompt) === 'shot',
  }))

  const livePrompts: Prompt[] = liveGenerations
    .filter((item) => item.prompt_text || item.stream_text)
    .map((item) => ({
      id: `live:${item.key}`,
      text: clipText(item.stream_text || item.prompt_text || item.item_name),
      type: mapLivePromptKind(item),
      references:
        item.thumbnail_url
          ? [{ thumbnail: item.thumbnail_url, weight: 1 }]
          : [],
      status: mapLiveStatus(item.status),
      phase: item.phase,
      editable: false,
      isStreaming: item.status === 'generating' || item.status === 'running',
      params:
        item.metadata && typeof item.metadata === 'object'
          ? item.metadata
          : undefined,
    }))

  if (persistedPrompts.length > 0 || livePrompts.length > 0) {
    return [...livePrompts, ...persistedPrompts]
  }

  return [
    ...shots.slice(0, 12).map((shot) => ({
      id: shot.id,
      text: shot.prompt,
      type: 'shot' as const,
      references: [],
      status: shot.status,
      editable: true,
    })),
    ...assets.slice(0, 12).map((asset) => ({
      id: asset.id,
      text: asset.prompt || asset.name,
      type: 'asset' as const,
      references: asset.thumbnail ? [{ thumbnail: asset.thumbnail, weight: 1 }] : [],
      status: asset.status,
      editable: false,
    })),
  ]
}

const PipelineDashboardPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  // Use React Query for data fetching - automatic deduplication
  const {
    data: currentProject,
    error: projectQueryError,
    isLoading: isProjectLoading,
  } = useProject(id)
  const {
    data: dashboardData,
    error: dashboardQueryError,
    isLoading: isDashboardLoading,
  } = useDashboardData(id)
  const { data: shots = [] } = useShots(id)
  const { data: assets = [] } = useAssets(id)
  const { data: prompts = [] } = usePrompts(id)
  const pipelineRealtime = usePipelineRealtime(id, dashboardData?.pipeline)

  const [selectedShot, setSelectedShot] = useState<Shot | null>(null)
  const [isExporting, setIsExporting] = useState(false)
  const [isUpdatingPipelineState, setIsUpdatingPipelineState] = useState(false)
  const statusRefreshTimerRef = useRef<number | null>(null)

  const invalidatePipelineStatusAndDashboard = useCallback(() => {
    if (!id) return
    void queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) })
    void queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(id) })
  }, [id, queryClient])

  const schedulePipelineStatusRefresh = useCallback(
    (delayMs = 500) => {
      if (!id) return
      if (statusRefreshTimerRef.current !== null) return
      statusRefreshTimerRef.current = window.setTimeout(() => {
        statusRefreshTimerRef.current = null
        invalidatePipelineStatusAndDashboard()
      }, delayMs)
    },
    [id, invalidatePipelineStatusAndDashboard]
  )

  const invalidatePipelinePrompts = useCallback(() => {
    if (!id) return
    void queryClient.invalidateQueries({ queryKey: pipelineKeys.prompts(id) })
  }, [id, queryClient])

  const markShotsGenerating = useCallback((shotIds: string[]) => {
    shotIds.forEach((shotId, index) => {
      pipelineRealtime.upsertLiveGeneration({
        key: `frame_generation:frame:${shotId}`,
        phase: 'frame_generation',
        item_type: 'frame',
        item_id: shotId,
        item_name: `Shot ${index + 1}`,
        status: 'generating',
        progress: 0,
        prompt_text: 'Regenerating shot',
        stream_text: 'Regenerating shot',
        updated_at: new Date().toISOString(),
      })
    })
  }, [pipelineRealtime])

  const markAssetsStatus = useCallback((assetIds: string[], status: Asset['status']) => {
    assetIds.forEach((assetId, index) => {
      pipelineRealtime.upsertLiveGeneration({
        key: `asset_generation:asset:${assetId}`,
        phase: 'asset_generation',
        item_type: 'asset',
        item_id: assetId,
        item_name: `Asset ${index + 1}`,
        status: status === 'failed' ? 'failed' : status === 'complete' ? 'complete' : 'generating',
        progress: status === 'complete' ? 100 : 0,
        prompt_text: status === 'complete' ? 'Asset approved' : 'Asset regeneration requested',
        stream_text: status === 'complete' ? 'Asset approved' : 'Asset regeneration requested',
        updated_at: new Date().toISOString(),
      })
    })
  }, [pipelineRealtime])

  const briefData = useMemo<CreativeBrief>(() => {
    // Try to get characters from master_script if available
    const masterScriptChars = currentProject?.master_script?.characters
    const mainCharacters = masterScriptChars
      ? Object.values(masterScriptChars).map((char: CharacterDefinition) => ({
          id: char.characterId,
          name: char.name,
          role: char.role,
          description: char.description || '',
        }))
      : []

    return {
      title: currentProject?.name || 'Project',
      logline: currentProject?.description || 'Generated brief ready for review',
      mainCharacters,
      setting: 'To be generated',
      visualStyle: 'cinematic',
      duration: '60s',
      technicalSpecs: {
        aspectRatio: '16:9',
        frameRate: '24',
        language: 'English',
        resolution: '1080p',
      },
    }
  }, [currentProject?.name, currentProject?.description, currentProject?.master_script])

  const scriptData = useMemo<Script>(() => ({
    title: currentProject?.name || 'Project',
    logline: currentProject?.description || 'Generated script draft',
    acts: [
      {
        id: 'act-1',
        number: 1,
        title: 'Act I',
        description: 'Generated script',
        scenes: shots.slice(0, 6).map((shot, index) => ({
          id: `scene-${index + 1}`,
          number: index + 1,
          title: `Scene ${index + 1}`,
          location: 'Generated location',
          timeOfDay: 'Day',
          shots: [{
            id: shot.id,
            number: shot.sequence,
            description: shot.description,
            duration: `00:${String(Math.max(shot.duration || 5, 5)).padStart(2, '0')}`,
          }],
        })),
      },
    ],
  }), [currentProject?.name, currentProject?.description, shots])

  // Derive state from React Query data - automatic deduplication via TanStack Query
  const derivedState = useMemo(() => {
    if (!id || !dashboardData) return EMPTY_STATE

    const promptByShotId = new Map<string, PromptContract>(
      prompts.map((prompt) => [prompt.shot_id, prompt])
    )

    const liveCurrentPhase = pipelineRealtime.currentPhase || dashboardData.pipeline.current_phase
    const phases: Phase[] = dashboardData.phases.map((phase) => ({
      id: phase.phase,
      name: PHASE_LABELS[phase.phase] || phase.phase,
      status:
        phase.phase === liveCurrentPhase
          ? getCurrentPhaseDisplayStatus(dashboardData.pipeline.status)
          : mapPhaseStatus(phase.status),
      progress:
        phase.phase === liveCurrentPhase
          ? pipelineRealtime.progress
          : phase.progress <= 1
            ? phase.progress * 100
            : phase.progress,
      description: PHASE_LABELS[phase.phase] || phase.phase,
      duration: undefined,
    }))

    const mappedShots = mergeShotsWithLiveGenerations(
      shots.map((shot) => ({
        id: shot.id,
        number: shot.sequence || 0,
        status: mapShotStatus(shot.status),
        duration: shot.duration,
        prompt: promptByShotId.get(shot.id)?.text || shot.description || 'Generated shot',
        motionDescription: '',
        thumbnail: (shot.metadata?.thumbnail_url as string | undefined) || undefined,
        videoUrl: (shot.metadata?.video_url as string | undefined) || undefined,
      })),
      pipelineRealtime.liveGenerations
    )

    const mappedAssets = mergeAssetsWithLiveGenerations(
      assets.map((asset) => ({
        id: asset.id,
        name: String(asset.metadata?.name || asset.type),
        type: mapAssetType(asset.type),
        thumbnail: asset.thumbnail_url || asset.url || '',
        qcScore: typeof asset.metadata?.qc_score === 'number' ? Number(asset.metadata.qc_score) : undefined,
        status: mapAssetStatus(asset.status),
        prompt: String(asset.metadata?.prompt || ''),
      })),
      pipelineRealtime.liveGenerations
    )

    const mappedPrompts = buildPromptFeed(
      prompts,
      mappedShots,
      mappedAssets,
      pipelineRealtime.liveGenerations
    )

    const activities: ActivityEvent[] = [
      ...pipelineRealtime.activityLog.map((entry) => ({
        id: entry.id,
        timestamp: new Date(entry.timestamp),
        category: (
          entry.type === 'error'
            ? 'error'
            : entry.type === 'warning'
              ? 'generation'
              : 'system'
        ) as ActivityEvent['category'],
        message: entry.message,
        status: (entry.type === 'error' ? 'error' : 'success') as ActivityEvent['status'],
      })),
      ...dashboardData.recent_activity.map((entry) => ({
        id: entry.id,
        timestamp: new Date(entry.timestamp),
        category: (
          entry.type === 'error'
            ? 'error'
            : entry.type === 'qc'
              ? 'qc'
              : entry.type === 'generation'
                ? 'generation'
                : 'system'
        ) as ActivityEvent['category'],
        message: entry.message,
        status: (entry.type === 'error' ? 'error' : 'success') as ActivityEvent['status'],
      })),
    ].slice(0, 100)

    const currentlyActivePhaseIndex = phases.findIndex((phase) => phase.status === 'in_progress')

    return {
      projectId: id,
      projectName: currentProject?.name || 'Project',
      currentPhase: currentlyActivePhaseIndex >= 0 ? currentlyActivePhaseIndex : phases.length,
      totalCost: Math.max(0, pipelineRealtime.totalCost),
      elapsedTime: 0,
      estimatedTimeRemaining: Math.max(0, pipelineRealtime.estimatedTimeRemaining),
      phases,
      shots: mappedShots,
      assets: mappedAssets,
      audioTracks: [],
      activities,
      prompts: mappedPrompts,
      isPaused: isPausedLikePipelineStatus(dashboardData.pipeline.status),
    }
  }, [
    assets,
    currentProject?.name,
    dashboardData,
    id,
    pipelineRealtime.activityLog,
    pipelineRealtime.currentPhase,
    pipelineRealtime.estimatedTimeRemaining,
    pipelineRealtime.liveGenerations,
    pipelineRealtime.progress,
    pipelineRealtime.totalCost,
    prompts,
    shots,
  ])

  const state = derivedState

  const checkpointAssets = useMemo<CheckpointAsset[]>(() => (
    state.assets.map((asset) => ({
      id: asset.id,
      name: asset.name,
      type: asset.type === 'character_ref' ? 'character' : asset.type === 'location_ref' ? 'location' : 'prop',
      thumbnail: asset.thumbnail,
      status: asset.status === 'complete' ? 'approved' : asset.status === 'failed' ? 'failed' : asset.status === 'generating' ? 'generating' : 'pending',
      qcScore: asset.qcScore,
      prompt: asset.prompt,
    }))
  ), [state.assets])

  useEffect(() => {
    if (!id) return

    const unsubscribers = [
      websocketService.subscribe('pipeline_phase_changed', () => {
        schedulePipelineStatusRefresh()
      }),
      websocketService.subscribe('phase_changed', () => {
        schedulePipelineStatusRefresh()
      }),
      websocketService.subscribe('pipeline_progress', () => {
        schedulePipelineStatusRefresh(1200)
      }),
      websocketService.subscribe('asset_generated', () => {
        queryClient.invalidateQueries({ queryKey: ['assets', 'list', id] })
        schedulePipelineStatusRefresh(200)
      }),
      websocketService.subscribe('shot_video_complete', () => {
        queryClient.invalidateQueries({ queryKey: ['shots', 'list', id] })
        schedulePipelineStatusRefresh(200)
      }),
      websocketService.subscribe('checkpoint_reached', () => {
        schedulePipelineStatusRefresh(100)
      }),
      websocketService.subscribe('stage_complete', () => {
        schedulePipelineStatusRefresh(100)
      }),
      websocketService.subscribe('scope_reached', () => {
        schedulePipelineStatusRefresh(100)
      }),
      websocketService.subscribe('pipeline_complete', () => {
        invalidatePipelineStatusAndDashboard()
        invalidatePipelinePrompts()
        queryClient.invalidateQueries({ queryKey: ['shots', 'list', id] })
        queryClient.invalidateQueries({ queryKey: ['assets', 'list', id] })
      }),
      websocketService.subscribe('pipeline_error', () => {
        schedulePipelineStatusRefresh(100)
      }),
    ]

    return () => {
      if (statusRefreshTimerRef.current !== null) {
        window.clearTimeout(statusRefreshTimerRef.current)
        statusRefreshTimerRef.current = null
      }
      unsubscribers.forEach((unsubscribe) => unsubscribe())
    }
  }, [
    id,
    invalidatePipelinePrompts,
    invalidatePipelineStatusAndDashboard,
    queryClient,
    schedulePipelineStatusRefresh,
  ])

  const checkpointPhase = (
    pipelineRealtime.checkpointRequired ||
    (dashboardData?.pipeline.status === PipelineStatus.CHECKPOINT
      ? dashboardData.pipeline.checkpoint_required || dashboardData.pipeline.current_phase || null
      : dashboardData?.pipeline.checkpoint_required || null) ||
    null
  ) as PipelinePhase | null

  const currentlyGenerating = useMemo(
    () => state.shots.filter((s) => s.status === 'generating').slice(0, 4),
    [state.shots]
  )

  const generatingProgress = Number(
    state.phases.find((phase) => phase.status === 'in_progress')?.progress || 0
  )

  const currentPhase =
    state.phases.find((phase) => phase.id === (pipelineRealtime.currentPhase || dashboardData?.pipeline.current_phase)) ||
    state.phases.find((phase) => phase.status === 'in_progress') ||
    null
  const completedShots = state.shots.filter((s) => s.status === 'complete').length
  const currentPipelineStatus = dashboardData?.pipeline.status || null
  const primaryAction = getPipelinePrimaryActionState(currentPipelineStatus)
  const phaseBadgeLabel = getPipelinePhaseBadgeLabel(currentPipelineStatus, currentPhase?.name || null)
  const getActionErrorMessage = (error: unknown, fallback: string) => (
    error instanceof Error ? error.message : fallback
  )

  const handlePause = async () => {
    if (!id) return
    try {
      setIsUpdatingPipelineState(true)
      await pipelineService.pausePipeline(id)
      invalidatePipelineStatusAndDashboard()
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to pause pipeline.'
      toast.error('Pipeline Action Failed', message)
    } finally {
      setIsUpdatingPipelineState(false)
    }
  }

  const handleResume = async () => {
    if (!id) return
    try {
      setIsUpdatingPipelineState(true)
      await pipelineService.resumePipeline(id)
      invalidatePipelineStatusAndDashboard()
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to resume pipeline.'
      toast.error('Pipeline Action Failed', message)
    } finally {
      setIsUpdatingPipelineState(false)
    }
  }

  const handleOpenProjectWorkspace = () => {
    if (!id) return
    navigate(`/project/${id}/details`)
  }

  const handleReturnToChat = () => navigate(`/project/${id}`)

  const handleExportAll = async () => {
    if (!id || isExporting) return
    setIsExporting(true)
    try {
      const downloadUrl = await exportService.exportProject(id)
      const link = document.createElement('a')
      link.href = downloadUrl
      link.download = `${state.projectName.replace(/[^a-z0-9]/gi, '_').toLowerCase()}_export.zip`
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(downloadUrl)
    } catch (error) {
      console.error('Export failed:', error)
      const message = error instanceof Error ? error.message : 'Failed to export project.'
      toast.error('Export Failed', message)
    } finally {
      setIsExporting(false)
    }
  }

  const handleRetryCurrent = async () => {
    if (!id || !currentPhase) return
    try {
      await pipelineService.retryPhase(id, currentPhase.id as PipelinePhase)
      invalidatePipelineStatusAndDashboard()
    } catch (error) {
      toast.error(
        'Retry Failed',
        getActionErrorMessage(error, 'Failed to retry the current pipeline phase.')
      )
    }
  }

  const handlePromptEdit = async (prompt: Prompt) => {
    if (!id || prompt.editable === false) return
    const updatedText = window.prompt('Edit prompt text', prompt.text)
    if (updatedText === null) return
    const text = updatedText.trim()
    if (!text || text === prompt.text.trim()) return
    try {
      await pipelineService.updatePrompt(id, prompt.id, { text })
      invalidatePipelinePrompts()
    } catch (error) {
      toast.error(
        'Prompt Update Failed',
        getActionErrorMessage(error, 'Failed to save prompt changes.')
      )
    }
  }

  const handlePromptRegenerate = async (prompt: Prompt) => {
    if (!id || prompt.editable === false) return
    const feedback = window.prompt('Optional regeneration feedback', '')
    try {
      await pipelineService.regeneratePrompt(id, prompt.id, feedback?.trim() || undefined)
      pipelineRealtime.upsertLiveGeneration({
        key: `shot_prompt_building:shot_prompt:${prompt.id}`,
        phase: prompt.phase || 'shot_prompt_building',
        item_type: 'shot_prompt',
        item_id: prompt.id,
        item_name: 'Regenerating prompt',
        status: 'generating',
        progress: 0,
        prompt_text: prompt.text,
        stream_text: feedback?.trim() || prompt.text,
        updated_at: new Date().toISOString(),
      })
      invalidatePipelinePrompts()
    } catch (error) {
      toast.error(
        'Prompt Regeneration Failed',
        getActionErrorMessage(error, 'Failed to regenerate the selected prompt.')
      )
    }
  }

  const handleAssetReplacement = async (asset: Asset) => {
    if (!id) return

    const input = document.createElement('input')
    input.type = 'file'
    input.accept = 'image/*,video/*,audio/*'
    input.onchange = async () => {
      const file = input.files?.[0]
      if (!file) return
      try {
        await assetService.replaceAsset(id, asset.id, file)
        queryClient.invalidateQueries({ queryKey: ['assets', 'list', id] })
        invalidatePipelineStatusAndDashboard()
      } catch (error) {
        toast.error(
          'Asset Update Failed',
          getActionErrorMessage(error, 'Failed to replace the selected asset.')
        )
      }
    }
    input.click()
  }

  const tabItems = [
    { value: 'shots', label: 'Shots' },
    { value: 'prompts', label: 'Prompts' },
    { value: 'assets', label: 'Assets' },
    { value: 'audio', label: 'Audio' },
    { value: 'activity', label: 'Activity' },
  ]

  const characters = state.assets.filter((a) => a.type === 'character_ref')
  const locations = state.assets.filter((a) => a.type === 'location_ref')

  if ((isProjectLoading || isDashboardLoading) && (!currentProject || !dashboardData)) {
    return (
      <Layout>
        <div className="flex h-[calc(100vh-4rem)] items-center justify-center">
          <Spinner size="lg" />
        </div>
      </Layout>
    )
  }

  if (projectQueryError || dashboardQueryError || !dashboardData) {
    const message =
      (dashboardQueryError instanceof Error && dashboardQueryError.message) ||
      (projectQueryError instanceof Error && projectQueryError.message) ||
      'Failed to load pipeline dashboard.'

    return (
      <Layout>
        <div className="flex h-[calc(100vh-4rem)] flex-col items-center justify-center px-6 text-center">
          <p className="mb-2 text-base font-medium text-error-700 dark:text-error-300">
            Unable to load pipeline dashboard
          </p>
          <p className="mb-4 max-w-md text-sm text-surface-600 dark:text-surface-400">
            {message}
          </p>
          <div className="flex gap-3">
            <Button variant="outline" onClick={() => navigate(`/project/${id}`)}>
              Return to Project
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                invalidatePipelineStatusAndDashboard()
              }}
            >
              Retry
            </Button>
          </div>
        </div>
      </Layout>
    )
  }

  if (!id || !currentProject) {
    return (
      <Layout>
        <div className="flex h-[calc(100vh-4rem)] flex-col items-center justify-center px-6 text-center">
          <p className="mb-4 text-surface-600 dark:text-surface-400">Project not found</p>
          <Button variant="primary" onClick={() => navigate('/dashboard')}>
            Back to Dashboard
          </Button>
        </div>
      </Layout>
    )
  }

  return (
    <Layout fullWidth>
      <div className="h-[calc(100vh-4rem)] flex flex-col">
        {/* Sub-header for pipeline-specific info */}
        <header className="shrink-0 bg-white dark:bg-surface-900 border-b border-neutral-200 dark:border-neutral-800">
          <div className="px-6 py-3 flex items-center justify-between">
            <div className="flex items-center gap-4">
              <h1 className="text-lg font-semibold text-surface-800 dark:text-surface-200">{state.projectName}</h1>
            </div>

            <div className="flex items-center gap-6">
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate(`/project/${id}/details`)}
                leftIcon={<FileSearch className="h-4 w-4" />}
              >
                View Project Details
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => { void handleExportAll() }}
                disabled={isExporting}
                leftIcon={<Download className="h-4 w-4" />}
              >
                {isExporting ? 'Exporting...' : 'Export All'}
              </Button>
              <div className="flex items-center gap-2">
                <span className="text-sm text-surface-500 dark:text-surface-400">Phase:</span>
                <Badge variant={currentPipelineStatus === PipelineStatus.FAILED ? 'error' : currentPhase ? 'info' : 'default'} dot>
                  {phaseBadgeLabel}
                </Badge>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm text-surface-500 dark:text-surface-400">Cost:</span>
                <span className="text-sm font-medium text-surface-700 dark:text-surface-300">${state.totalCost.toFixed(2)}</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm text-surface-500 dark:text-surface-400">Time:</span>
                <span className="text-sm font-medium text-surface-700 dark:text-surface-300">
                  {Math.floor(state.elapsedTime / 60)}m
                </span>
              </div>
            </div>
          </div>
          {pipelineRealtime.pipelineError && (
            <div className="px-6 pb-3">
              <div className="rounded-md border border-error-300 bg-error-50 px-3 py-2 text-sm text-error-700 dark:border-error-800 dark:bg-error-950/50 dark:text-error-300">
                {pipelineRealtime.pipelineError}
              </div>
            </div>
          )}
        </header>

        <div className="flex-1 flex overflow-hidden">
          <div className="flex-1 p-6 overflow-auto">
            <Tabs items={tabItems} defaultValue="shots">
              <TabsContent value="shots">
                <ShotsTab
                  shots={state.shots}
                  currentlyGenerating={currentlyGenerating}
                  generatingProgress={generatingProgress}
                  estimatedTimeRemaining={state.estimatedTimeRemaining}
                  onShotClick={setSelectedShot}
                  onBatchRegenerate={async (shots) => {
                    if (!shots.length) return
                    markShotsGenerating(shots.map((shot) => shot.id))
                    try {
                      await Promise.all(shots.map((shot) => shotService.regenerateShot(shot.id)))
                      queryClient.invalidateQueries({ queryKey: ['shots', 'list', id] })
                    } catch (error) {
                      toast.error(
                        'Shot Regeneration Failed',
                        getActionErrorMessage(error, 'Failed to regenerate one or more shots.')
                      )
                      queryClient.invalidateQueries({ queryKey: ['shots', 'list', id] })
                    }
                  }}
                />
              </TabsContent>

              <TabsContent value="prompts">
                <PromptsTab
                  prompts={state.prompts}
                  onEdit={(prompt) => {
                    void handlePromptEdit(prompt)
                  }}
                  onRegenerate={(prompt) => {
                    void handlePromptRegenerate(prompt)
                  }}
                />
              </TabsContent>

              <TabsContent value="assets">
                <AssetsTab
                  assets={state.assets}
                  onViewDetails={() => undefined}
                  onEdit={(asset) => {
                    void handleAssetReplacement(asset)
                  }}
                  onRegenerate={async (asset) => {
                    if (!id) return
                    markAssetsStatus([asset.id], 'generating')
                    try {
                      await pipelineService.regenerateAssets(
                        id,
                        [asset.id],
                        'Please regenerate this asset.'
                      )
                      invalidatePipelineStatusAndDashboard()
                    } catch (error) {
                      toast.error(
                        'Asset Regeneration Failed',
                        getActionErrorMessage(error, 'Failed to regenerate the selected asset.')
                      )
                      invalidatePipelineStatusAndDashboard()
                    }
                  }}
                />
              </TabsContent>

              <TabsContent value="audio">
                <AudioTab
                  tracks={state.audioTracks}
                  onPreview={() => undefined}
                  onRegenerate={() => {
                    void handleRetryCurrent()
                  }}
                  onEdit={() => handleReturnToChat()}
                />
              </TabsContent>

              <TabsContent value="activity">
                <ActivityLogTab
                  activities={state.activities}
                  onViewItem={() => undefined}
                />
              </TabsContent>
            </Tabs>
          </div>

          <div className="w-[35%] p-6 space-y-6 bg-white dark:bg-surface-900 border-l border-neutral-200 dark:border-neutral-800 overflow-auto">
            <Card className="p-4">
              <h3 className="text-sm font-semibold text-surface-700 dark:text-surface-300 mb-4">Pipeline Progress</h3>
              <PhaseTimeline
                phases={state.phases}
                currentPhase={state.currentPhase}
                onPhaseClick={async (phase) => {
                  if (phase.status === 'failed' && id) {
                    try {
                      await pipelineService.retryPhase(id, phase.id as PipelinePhase)
                      invalidatePipelineStatusAndDashboard()
                    } catch (error) {
                      toast.error(
                        'Retry Failed',
                        getActionErrorMessage(error, 'Failed to retry the selected pipeline phase.')
                      )
                    }
                  }
                }}
              />
            </Card>

            <QuickStats
              duration={state.elapsedTime}
              shotsComplete={completedShots}
              shotsTotal={state.shots.length}
              cost={state.totalCost}
              eta={state.estimatedTimeRemaining}
            />

            {currentlyGenerating.length > 0 && (
              <CurrentlyGenerating
                shot={currentlyGenerating[0]}
                progress={generatingProgress}
                estimatedTimeRemaining={120}
              />
            )}

            <Card className="p-4">
              <h3 className="text-sm font-semibold text-surface-700 dark:text-surface-300 mb-4">References</h3>
              <ReferencePreview
                characters={characters}
                locations={locations}
                onAssetClick={() => undefined}
              />
            </Card>

            <ActionButtons
              isPaused={state.isPaused}
              primaryActionDisabled={primaryAction.disabled}
              primaryActionLabel={primaryAction.label}
              primaryActionLoading={isUpdatingPipelineState}
              onPause={() => {
                void handlePause()
              }}
              onResume={() => {
                void handleResume()
              }}
              onOpenProjectWorkspace={handleOpenProjectWorkspace}
              onReturnToChat={handleReturnToChat}
            />
          </div>
        </div>
      </div>

      <ShotDetailModal
        shot={selectedShot}
        open={selectedShot !== null}
        onClose={() => setSelectedShot(null)}
        onRegenerate={(shot) => {
          markShotsGenerating([shot.id])
          void (async () => {
            await shotService.regenerateShot(shot.id)
            invalidatePipelineStatusAndDashboard()
          })()
        }}
        onEditPrompt={() => handleReturnToChat()}
      />

      <BriefReviewModal
        open={checkpointPhase === PipelinePhase.IDEATION}
        onClose={() => undefined}
        brief={briefData}
        onApprove={async () => {
          if (!id) return
          await pipelineService.approveBrief(id)
          invalidatePipelineStatusAndDashboard()
        }}
        onStartOver={async () => {
          if (!id) return
          await pipelineService.editBrief(id, { synopsis: 'Please revise the brief using the latest feedback.' })
          invalidatePipelineStatusAndDashboard()
        }}
      />

      <ScriptReviewModal
        open={checkpointPhase === PipelinePhase.SCRIPT_GENERATION}
        onClose={() => undefined}
        script={scriptData}
        onApprove={async () => {
          if (!id) return
          await pipelineService.resumePipeline(id)
          invalidatePipelineStatusAndDashboard()
        }}
        onRequestChanges={async () => {
          if (!id) return
          await pipelineService.retryPhase(id, PipelinePhase.SCRIPT_GENERATION)
          invalidatePipelineStatusAndDashboard()
        }}
      />

      <AssetGalleryModal
        open={checkpointPhase === PipelinePhase.ASSET_GENERATION}
        onClose={() => undefined}
        assets={checkpointAssets}
        onApprove={async (assetId) => {
          if (!id) return
          await pipelineService.approveAssets(id, [assetId])
          markAssetsStatus([assetId], 'complete')
          invalidatePipelineStatusAndDashboard()
        }}
        onApproveAll={async (type) => {
          if (!id) return
          const approvedAssetIds = checkpointAssets
            .filter((asset) => (type ? asset.type === type : true))
            .map((asset) => asset.id)
          if (approvedAssetIds.length === 0) return
          await pipelineService.approveAssets(id, approvedAssetIds)
          markAssetsStatus(approvedAssetIds, 'complete')
          invalidatePipelineStatusAndDashboard()
        }}
        onRegenerate={async (assetId, feedback) => {
          if (!id) return
          markAssetsStatus([assetId], 'generating')
          await pipelineService.regenerateAssets(id, [assetId], feedback || 'Please regenerate this asset.')
          invalidatePipelineStatusAndDashboard()
        }}
        onContinue={async () => {
          if (!id) return
          const approvedAssetIds = checkpointAssets.map((asset) => asset.id)
          await pipelineService.approveAssets(id, approvedAssetIds)
          markAssetsStatus(approvedAssetIds, 'complete')
          invalidatePipelineStatusAndDashboard()
        }}
      />
    </Layout>
  )
}

export default PipelineDashboardPage
