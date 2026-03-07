import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Card } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Tabs, TabsContent } from '../components/ui/Tabs'
import { Layout } from '../components/layout/Layout'
import { useProjectStore } from '../stores/projectStore'
import { websocketService } from '../services/websocketService'
import { pipelineService, type PromptContract } from '../services/pipelineService'
import { shotService } from '../services/shotService'
import { assetService } from '../services/assetService'
import { exportService } from '../services/exportService'
import { Download } from 'lucide-react'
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
import { extractCreativeBriefSource, normalizeCreativeBrief } from '../lib/creativeBrief'
import type { CheckpointData } from '../types'
import { PipelinePhase } from '@madnis-media/shared'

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
  if (status === 'running') return 'in_progress'
  if (status === 'complete' || status === 'completed') return 'completed'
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

const PipelineDashboardPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { currentProject, fetchProject } = useProjectStore()

  const [state, setState] = useState<PipelineState>(EMPTY_STATE)
  const [selectedShot, setSelectedShot] = useState<Shot | null>(null)
  const [checkpointPhase, setCheckpointPhase] = useState<PipelinePhase | null>(null)
  const [checkpointData, setCheckpointData] = useState<CheckpointData | null>(null)
  const [pipelineError, setPipelineError] = useState<string | null>(null)
  const [isExporting, setIsExporting] = useState(false)
  const latestHydrateIdRef = useRef(0)

  const markShotsGenerating = useCallback((shotIds: string[]) => {
    if (shotIds.length === 0) return

    const shotIdSet = new Set(shotIds)
    setState((prev) => ({
      ...prev,
      shots: prev.shots.map((shot) =>
        shotIdSet.has(shot.id) ? { ...shot, status: 'generating' } : shot
      ),
    }))
  }, [])

  const markAssetsStatus = useCallback((assetIds: string[], status: Asset['status']) => {
    const assetIdSet = new Set(assetIds)
    setState((prev) => ({
      ...prev,
      assets: prev.assets.map((asset) => {
        const shouldUpdate = assetIds.length === 0 || assetIdSet.has(asset.id)
        return shouldUpdate ? { ...asset, status } : asset
      }),
    }))
  }, [])

  const briefData = useMemo<CreativeBrief>(() => normalizeCreativeBrief(
    extractCreativeBriefSource(checkpointData, currentProject),
    {
      title: currentProject?.name || state.projectName,
      logline: currentProject?.description || 'Generated brief ready for review',
      setting: 'To be generated',
    },
  ), [checkpointData, currentProject, state.projectName])

  const scriptData = useMemo<Script>(() => ({
    title: currentProject?.name || state.projectName,
    logline: currentProject?.description || 'Generated script draft',
    acts: [
      {
        id: 'act-1',
        number: 1,
        title: 'Act I',
        description: 'Generated script',
        scenes: state.shots.slice(0, 6).map((shot, index) => ({
          id: `scene-${index + 1}`,
          number: index + 1,
          title: `Scene ${index + 1}`,
          location: 'Generated location',
          timeOfDay: 'Day',
          shots: [{
            id: shot.id,
            number: shot.number,
            description: shot.prompt,
            duration: `00:${String(Math.max(shot.duration || 5, 5)).padStart(2, '0')}`,
          }],
        })),
      },
    ],
  }), [currentProject?.name, currentProject?.description, state.projectName, state.shots])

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

  const hydrate = useCallback(async () => {
    if (!id) return

    const requestId = ++latestHydrateIdRef.current

    const [dashboard, shotsResult, assetsResult, promptContracts] = await Promise.all([
      pipelineService.getDashboardData(id),
      shotService.getShots(id),
      assetService.getAssets(id),
      pipelineService.getPrompts(id).catch(() => []),
      fetchProject(id),
    ])

    const promptByShotId = new Map<string, PromptContract>(
      promptContracts.map((prompt) => [prompt.shot_id, prompt])
    )

    const phases: Phase[] = dashboard.phases.map((phase) => ({
      id: phase.phase,
      name: PHASE_LABELS[phase.phase] || phase.phase,
      status: mapPhaseStatus(phase.status),
      progress: phase.progress <= 1 ? phase.progress * 100 : phase.progress,
      description: PHASE_LABELS[phase.phase] || phase.phase,
      duration: undefined,
    }))

    const shots: Shot[] = shotsResult.data.map((shot) => ({
      id: shot.id,
      number: shot.sequence || 0,
      status: mapShotStatus(shot.status),
      duration: shot.duration,
      prompt: promptByShotId.get(shot.id)?.text || shot.description || 'Generated shot',
      motionDescription: '',
      thumbnail: (shot.metadata.thumbnail_url as string | undefined) || undefined,
      videoUrl: (shot.metadata.video_url as string | undefined) || undefined,
    }))

    const assets: Asset[] = assetsResult.data.map((asset) => ({
      id: asset.id,
      name: String(asset.metadata.name || asset.type),
      type: mapAssetType(asset.type),
      thumbnail: asset.thumbnail_url || asset.url || '',
      qcScore: typeof asset.metadata.qc_score === 'number' ? Number(asset.metadata.qc_score) : undefined,
      status: mapAssetStatus(asset.status),
      prompt: String(asset.metadata.prompt || ''),
    }))

    const prompts: Prompt[] = promptContracts.length > 0
      ? promptContracts.map((prompt) => ({
          id: prompt.id,
          text: prompt.text,
          type: 'shot',
          references: mapPromptReferences(prompt),
          status: mapPromptStatus(prompt),
          params: prompt.generation_params,
          qcScore:
            typeof prompt.generation_params?.qc_score === 'number'
              ? Number(prompt.generation_params.qc_score)
              : undefined,
        }))
      : [
          ...shots.slice(0, 12).map((shot) => ({
            id: shot.id,
            text: shot.prompt,
            type: 'shot' as const,
            references: [],
            status: shot.status,
          })),
          ...assets.slice(0, 12).map((asset) => ({
            id: asset.id,
            text: asset.prompt || asset.name,
            type: 'asset' as const,
            references: asset.thumbnail ? [{ thumbnail: asset.thumbnail, weight: 1 }] : [],
            status: asset.status,
          })),
        ]

    const activities: ActivityEvent[] = dashboard.recent_activity.map((entry) => ({
      id: entry.id,
      timestamp: new Date(entry.timestamp),
      category: entry.type === 'error' ? 'error' : entry.type === 'qc' ? 'qc' : entry.type === 'generation' ? 'generation' : 'system',
      message: entry.message,
      status: entry.type === 'error' ? 'error' : 'success',
    }))

    const currentlyActivePhaseIndex = phases.findIndex((phase) => phase.status === 'in_progress')

    if (requestId !== latestHydrateIdRef.current) {
      return
    }

    const resolvedProjectName = useProjectStore.getState().currentProject?.name || currentProject?.name || 'Project'

    setState({
      projectId: id,
      projectName: resolvedProjectName,
      currentPhase: currentlyActivePhaseIndex >= 0 ? currentlyActivePhaseIndex : phases.length,
      totalCost: 0,
      elapsedTime: 0,
      estimatedTimeRemaining: 0,
      phases,
      shots,
      assets,
      audioTracks: [],
      activities,
      prompts,
      isPaused: dashboard.pipeline.status === 'paused',
    })

    setCheckpointData(dashboard.pipeline.checkpoint_data ?? null)

    if (dashboard.pipeline.checkpoint_required) {
      setCheckpointPhase(dashboard.pipeline.checkpoint_required as PipelinePhase)
      return
    }
    setCheckpointData(null)
    setCheckpointPhase(null)
  }, [id, fetchProject, currentProject?.name])

  useEffect(() => {
    void hydrate()
  }, [hydrate])

  useEffect(() => {
    if (!id) return

    websocketService.connect(id)
    const unsubscribers = [
      websocketService.subscribe('pipeline_phase_changed', () => {
        void hydrate()
      }),
      websocketService.subscribe('phase_changed', () => {
        void hydrate()
      }),
      websocketService.subscribe('pipeline_progress', () => {
        void hydrate()
      }),
      websocketService.subscribe('asset_generated', () => {
        void hydrate()
      }),
      websocketService.subscribe('shot_video_complete', () => {
        void hydrate()
      }),
      websocketService.subscribe('cost_updated', (payload) => {
        const data = payload as Record<string, unknown>
        const totalCost = Number(data.total_cost ?? 0)
        setState((prev) => ({
          ...prev,
          totalCost: Number.isFinite(totalCost) ? Math.max(0, totalCost) : prev.totalCost,
        }))
      }),
      websocketService.subscribe('time_estimate', (payload) => {
        const data = payload as Record<string, unknown>
        const estimated = Number(data.estimated_seconds ?? 0)
        setState((prev) => ({
          ...prev,
          estimatedTimeRemaining: Number.isFinite(estimated) ? Math.max(0, estimated) : prev.estimatedTimeRemaining,
        }))
      }),
      websocketService.subscribe('checkpoint_reached', (payload) => {
        const data = payload as Record<string, unknown>
        setCheckpointPhase((data.phase as PipelinePhase) || PipelinePhase.IDEATION)
        void hydrate()
      }),
      websocketService.subscribe('pipeline_complete', () => {
        setCheckpointPhase(null)
        setPipelineError(null)
        void hydrate()
      }),
      websocketService.subscribe('pipeline_error', (payload) => {
        const data = payload as Record<string, unknown>
        setPipelineError(String(data.error || 'Pipeline failed unexpectedly'))
        void hydrate()
      }),
      websocketService.subscribe('processing_log', (payload) => {
        const data = payload as Record<string, unknown>
        const level = String(data.level || 'info')
        const status: ActivityEvent['status'] = level === 'error' ? 'error' : 'success'
        const category: ActivityEvent['category'] =
          level === 'error' ? 'error' : level === 'warning' ? 'generation' : 'system'
        setState((prev) => ({
          ...prev,
          activities: [
            {
              id: `processing-log-${Date.now()}`,
              timestamp: new Date(),
              category,
              message: String(data.message || 'Processing update'),
              status,
            },
            ...prev.activities,
          ].slice(0, 100),
        }))
      }),
      websocketService.subscribe('asset_qc_result', (payload) => {
        const data = payload as Record<string, unknown>
        const assetId = String(data.asset_id || '')
        const score = Number(data.qc_score)
        const passed = data.passed !== false
        const activityStatus: ActivityEvent['status'] = passed ? 'success' : 'error'

        setState((prev) => ({
          ...prev,
          assets: prev.assets.map((asset) => {
            if (asset.id !== assetId) return asset
            return {
              ...asset,
              qcScore: Number.isFinite(score) ? score : asset.qcScore,
              status: passed ? asset.status : 'failed',
            }
          }),
          activities: [
            {
              id: `qc-${assetId}-${Date.now()}`,
              timestamp: new Date(),
              category: 'qc' as const,
              message: passed
                ? `Asset ${assetId} passed QC`
                : `Asset ${assetId} failed QC`,
              status: activityStatus,
            },
            ...prev.activities,
          ].slice(0, 100),
        }))
      }),
      websocketService.subscribe('shot_failed', (payload) => {
        const data = payload as Record<string, unknown>
        const shotId = String(data.shot_id || '')
        const error = String(data.error || 'Shot generation failed')
        setState((prev) => ({
          ...prev,
          shots: prev.shots.map((shot) => {
            if (shot.id !== shotId) return shot
            return { ...shot, status: 'failed' }
          }),
          activities: [
            {
              id: `failed-${shotId}-${Date.now()}`,
              timestamp: new Date(),
              category: 'error' as const,
              message: error,
              status: 'error' as const,
            },
            ...prev.activities,
          ].slice(0, 100),
        }))
      }),
    ]

    return () => {
      unsubscribers.forEach((unsubscribe) => unsubscribe())
      websocketService.disconnect()
    }
  }, [id, hydrate])

  const currentlyGenerating = useMemo(
    () => state.shots.find((s) => s.status === 'generating') || null,
    [state.shots]
  )

  const generatingProgress = Number(
    state.phases.find((phase) => phase.status === 'in_progress')?.progress || 0
  )

  const currentPhase = state.phases.find((p) => p.status === 'in_progress')
  const completedShots = state.shots.filter((s) => s.status === 'complete').length

  const handlePause = async () => {
    if (!id) return
    await pipelineService.pausePipeline(id)
    void hydrate()
  }

  const handleResume = async () => {
    if (!id) return
    await pipelineService.resumePipeline(id)
    void hydrate()
  }

  const handleExport = () => {
    if (!id) return
    navigate(`/project/${id}`)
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
      alert('Failed to export project. Please try again.')
    } finally {
      setIsExporting(false)
    }
  }

  const handleRetryCurrent = async () => {
    if (!id || !currentPhase) return
    await pipelineService.retryPhase(id, currentPhase.id as PipelinePhase)
    void hydrate()
  }

  const handlePromptEdit = async (prompt: Prompt) => {
    if (!id) return
    const updatedText = window.prompt('Edit prompt text', prompt.text)
    if (updatedText === null) return
    const text = updatedText.trim()
    if (!text || text === prompt.text.trim()) return
    await pipelineService.updatePrompt(id, prompt.id, { text })
    setState((prev) => ({
      ...prev,
      prompts: prev.prompts.map((entry) =>
        entry.id === prompt.id ? { ...entry, text } : entry
      ),
    }))
    void hydrate()
  }

  const handlePromptRegenerate = async (prompt: Prompt) => {
    if (!id) return
    const feedback = window.prompt('Optional regeneration feedback', '')
    await pipelineService.regeneratePrompt(id, prompt.id, feedback?.trim() || undefined)
    setState((prev) => ({
      ...prev,
      prompts: prev.prompts.map((entry) =>
        entry.id === prompt.id ? { ...entry, status: 'generating' } : entry
      ),
    }))
    void hydrate()
  }

  const handleAssetReplacement = async (asset: Asset) => {
    if (!id) return

    const input = document.createElement('input')
    input.type = 'file'
    input.accept = 'image/*,video/*,audio/*'
    input.onchange = async () => {
      const file = input.files?.[0]
      if (!file) return
      const replacedAsset = await assetService.replaceAsset(id, asset.id, file)
      setState((prev) => ({
        ...prev,
        assets: prev.assets.map((entry) => {
          if (entry.id !== asset.id) return entry
          return {
            ...entry,
            name: String(replacedAsset.metadata.name || replacedAsset.type),
            type: mapAssetType(replacedAsset.type),
            thumbnail: replacedAsset.thumbnail_url || replacedAsset.url || entry.thumbnail,
            qcScore:
              typeof replacedAsset.metadata.qc_score === 'number'
                ? Number(replacedAsset.metadata.qc_score)
                : entry.qcScore,
            status: mapAssetStatus(replacedAsset.status),
            prompt: String(replacedAsset.metadata.prompt || entry.prompt),
          }
        }),
      }))
      void hydrate()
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
                onClick={() => { void handleExportAll() }}
                disabled={isExporting}
                leftIcon={<Download className="h-4 w-4" />}
              >
                {isExporting ? 'Exporting...' : 'Export All'}
              </Button>
              <div className="flex items-center gap-2">
                <span className="text-sm text-surface-500 dark:text-surface-400">Phase:</span>
                <Badge variant={currentPhase ? 'info' : 'default'} dot>
                  {currentPhase?.name || 'Complete'}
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
          {pipelineError && (
            <div className="px-6 pb-3">
              <div className="rounded-md border border-error-300 bg-error-50 px-3 py-2 text-sm text-error-700 dark:border-error-800 dark:bg-error-950/50 dark:text-error-300">
                {pipelineError}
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
                    await Promise.all(shots.map((shot) => shotService.regenerateShot(shot.id)))
                    void hydrate()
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
                    await pipelineService.regenerateAssets(id, [asset.id], 'Please regenerate this asset.')
                    void hydrate()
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
                    await pipelineService.retryPhase(id, phase.id as PipelinePhase)
                    void hydrate()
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

            {currentlyGenerating && (
              <CurrentlyGenerating
                shot={currentlyGenerating}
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
              onPause={() => {
                void handlePause()
              }}
              onResume={() => {
                void handleResume()
              }}
              onExport={handleExport}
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
            void hydrate()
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
          setCheckpointPhase(null)
          void hydrate()
        }}
        onStartOver={async () => {
          if (!id) return
          await pipelineService.editBrief(id, { synopsis: 'Please revise the brief using the latest feedback.' })
          setCheckpointPhase(null)
          void hydrate()
        }}
      />

      <ScriptReviewModal
        open={checkpointPhase === PipelinePhase.SCRIPT_GENERATION}
        onClose={() => undefined}
        script={scriptData}
        onApprove={async () => {
          if (!id) return
          await pipelineService.resumePipeline(id)
          setCheckpointPhase(null)
          void hydrate()
        }}
        onRequestChanges={async () => {
          if (!id) return
          await pipelineService.retryPhase(id, PipelinePhase.SCRIPT_GENERATION)
          setCheckpointPhase(null)
          void hydrate()
        }}
      />

      <AssetGalleryModal
        open={checkpointPhase === PipelinePhase.ASSET_GENERATION}
        onClose={() => undefined}
        assets={checkpointAssets}
        onApprove={async () => {
          if (!id) return
          await pipelineService.approveAssets(id, [])
          markAssetsStatus([], 'complete')
          setCheckpointPhase(null)
          void hydrate()
        }}
        onApproveAll={async () => {
          if (!id) return
          const approvedAssetIds = checkpointAssets.map((asset) => asset.id)
          await pipelineService.approveAssets(id, approvedAssetIds)
          markAssetsStatus(approvedAssetIds, 'complete')
          setCheckpointPhase(null)
          void hydrate()
        }}
        onRegenerate={async (assetId, feedback) => {
          if (!id) return
          markAssetsStatus([assetId], 'generating')
          await pipelineService.regenerateAssets(id, [assetId], feedback || 'Please regenerate this asset.')
          void hydrate()
        }}
        onContinue={async () => {
          if (!id) return
          const approvedAssetIds = checkpointAssets.map((asset) => asset.id)
          await pipelineService.approveAssets(id, approvedAssetIds)
          markAssetsStatus(approvedAssetIds, 'complete')
          setCheckpointPhase(null)
          void hydrate()
        }}
      />
    </Layout>
  )
}

export default PipelineDashboardPage
