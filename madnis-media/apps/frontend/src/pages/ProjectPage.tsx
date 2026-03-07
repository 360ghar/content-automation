import React, { useState, useEffect, useCallback, useMemo } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useChatStore } from '../stores/chatStore'
import { useProjectStore } from '../stores/projectStore'
import { usePipelineStore } from '../stores/pipelineStore'
import { websocketService } from '../services/websocketService'
import { ChatContainer, ChatInput, ContextSidebar } from '../components/chat'
import { Layout } from '../components/layout/Layout'
import {
  BriefReviewModal,
  AssetGalleryModal,
  ScriptReviewModal,
  type CreativeBrief,
  type Script,
} from '../components/checkpoints'
import type { Asset as CheckpointAsset } from '../components/assets/AssetCard'
import { extractCreativeBriefSource, normalizeCreativeBrief } from '../lib/creativeBrief'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { Spinner } from '../components/ui/Spinner'
import { Settings, Pencil, Check, X } from 'lucide-react'
import { PipelinePhase as PP } from '@madnis-media/shared'
import type { Message, PipelinePhase } from '../types'

const PHASE_LABELS: Record<PipelinePhase, string> = {
  [PP.IDEATION]: 'Ideation',
  [PP.SCRIPT_GENERATION]: 'Script',
  [PP.ASSET_GENERATION]: 'Assets',
  [PP.SHOT_PROMPT_BUILDING]: 'Shot Prompts',
  [PP.FRAME_GENERATION]: 'Frames',
  [PP.VIDEO_GENERATION]: 'Video',
  [PP.AUDIO_PRODUCTION]: 'Audio',
  [PP.ASSEMBLY_EXPORT]: 'Export',
}

const ProjectPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const isNewProjectRoute = !id

  const {
    currentProject: storeCurrentProject,
    isLoading: projectLoading,
    fetchProject,
    createProject,
    updateProject,
    setCurrentProject,
  } = useProjectStore()

  const {
    messages,
    isLoading: chatLoading,
    isStreaming,
    sendMessage,
    ideaDocument,
    clearMessages,
    setMessages,
  } = useChatStore()

  const {
    currentPhase,
    progress,
    estimatedTime,
    assets,
    checkpointData,
    shotProgress,
    currentOperation,
    activityLog,
    fetchStatus,
    handleCheckpoint,
    reset,
  } = usePipelineStore()

  const [isEditingTitle, setIsEditingTitle] = useState(false)
  const [editedTitle, setEditedTitle] = useState('')
  const [contextPanelCollapsed, setContextPanelCollapsed] = useState(false)
  const [pipelineError, setPipelineError] = useState<string | null>(null)
  const [isCreatingProject, setIsCreatingProject] = useState(false)
  const [hasResolvedProjectLookup, setHasResolvedProjectLookup] = useState(() => !id)

  const currentProject = isNewProjectRoute || storeCurrentProject?.id === id ? storeCurrentProject : null

  useEffect(() => {
    if (!id) {
      setHasResolvedProjectLookup(true)
      return
    }

    let isActive = true
    const hasCurrentProject = useProjectStore.getState().currentProject?.id === id

    setHasResolvedProjectLookup(hasCurrentProject)
    void fetchStatus(id)
    void fetchProject(id).finally(() => {
      if (isActive) {
        setHasResolvedProjectLookup(true)
      }
    })

    return () => {
      isActive = false
    }
  }, [id, fetchProject, fetchStatus])

  useEffect(() => {
    if (!isNewProjectRoute) return

    setCurrentProject(null)
    clearMessages()
    setMessages([
      {
        id: `msg_welcome_${Date.now()}`,
        role: 'assistant',
        content: 'Welcome to Madnis Media. Share your video idea and I will help shape it into a production-ready brief.',
        created_at: new Date().toISOString(),
      },
    ])
    reset()
    setPipelineError(null)
  }, [isNewProjectRoute, setCurrentProject, clearMessages, setMessages, reset])

  useEffect(() => {
    if (!id) return

    websocketService.connect(id)

    const unsubscribers = [
      websocketService.subscribe('pipeline_phase_changed', (payload) => {
        const data = payload as Record<string, unknown>
        const phase = String(data.phase || data.current_phase || '') as PipelinePhase
        if (phase) usePipelineStore.getState().onPhaseChange(phase)
      }),
      websocketService.subscribe('phase_changed', (payload) => {
        const data = payload as Record<string, unknown>
        const phase = String(data.phase || data.current_phase || '') as PipelinePhase
        if (phase) usePipelineStore.getState().onPhaseChange(phase)
      }),
      websocketService.subscribe('pipeline_progress', (payload) => {
        const data = payload as Record<string, unknown>
        const raw = Number(data.overall_progress ?? data.progress ?? 0)
        const next = raw <= 1 ? raw * 100 : raw
        usePipelineStore.getState().onProgressUpdate(next)
      }),
      websocketService.subscribe('asset_generated', (payload) => {
        const data = payload as Record<string, unknown>
        usePipelineStore.getState().onAssetGenerated({
          id: String(data.asset_id || data.id || ''),
          type: String(data.asset_type || data.type || 'image') as never,
          url: String(data.url || data.file_url || ''),
          thumbnail_url: (data.thumbnail_url as string | undefined) || undefined,
          metadata: (data.metadata as Record<string, unknown>) || {},
          created_at: String(data.created_at || new Date().toISOString()),
          project_id: id,
        })
      }),
      websocketService.subscribe('shot_video_complete', (payload) => {
        const data = payload as Record<string, unknown>
        usePipelineStore.getState().onShotComplete({
          id: String(data.shot_id || data.id || ''),
          sequence: Number(data.sequence || data.order_index || 0),
          description: String(data.description || data.action_description || 'Generated shot'),
          duration: Number(data.duration || data.duration_seconds || 0),
          assets: [],
          status: 'completed',
          thumbnail_url: (data.thumbnail_url as string | undefined) || undefined,
          video_url: (data.video_url as string | undefined) || undefined,
        })
      }),
      websocketService.subscribe('cost_updated', (payload) => {
        const data = payload as Record<string, unknown>
        usePipelineStore.getState().onCostUpdated(Number(data.total_cost ?? 0))
      }),
      websocketService.subscribe('time_estimate', (payload) => {
        const data = payload as Record<string, unknown>
        usePipelineStore.getState().onTimeEstimateUpdated(Number(data.estimated_seconds ?? 0))
      }),
      websocketService.subscribe('checkpoint_reached', (payload) => {
        const data = payload as Record<string, unknown>
        const pipelineState = usePipelineStore.getState()
        const phase = String(data.phase || pipelineState.currentPhase || PP.IDEATION) as PipelinePhase
        pipelineState.onCheckpointReached({
          phase,
          progress: pipelineState.progress,
          shots: [],
          assets: pipelineState.assets,
          decisions: (data.context as Record<string, unknown>) || {},
          timestamp: new Date().toISOString(),
        })
      }),
      websocketService.subscribe('pipeline_error', (payload) => {
        const data = payload as Record<string, unknown>
        setPipelineError(String(data.error || 'Pipeline failed unexpectedly'))
      }),
      websocketService.subscribe('processing_log', (payload) => {
        const data = payload as Record<string, unknown>
        const level = String(data.level || 'info')
        const message = String(data.message || 'Processing update')
        usePipelineStore.getState().addActivity({
          type: level === 'error' ? 'error' : level === 'warning' ? 'warning' : 'info',
          message,
          details: (data.details as Record<string, unknown>) || data,
        })
      }),
      websocketService.subscribe('asset_qc_result', (payload) => {
        const data = payload as Record<string, unknown>
        const assetId = String(data.asset_id || '')
        const qcScore = Number(data.qc_score)
        const passed = data.passed !== false
        usePipelineStore.getState().addActivity({
          type: passed ? 'success' : 'warning',
          message: passed
            ? `Asset ${assetId} passed QC${Number.isFinite(qcScore) ? ` (${qcScore}%)` : ''}`
            : `Asset ${assetId} failed QC${Number.isFinite(qcScore) ? ` (${qcScore}%)` : ''}`,
          details: data,
        })
      }),
      websocketService.subscribe('shot_failed', (payload) => {
        const data = payload as Record<string, unknown>
        const error = String(data.error || 'Shot generation failed')
        setPipelineError(error)
        usePipelineStore.getState().addActivity({
          type: 'error',
          message: error,
          details: data,
        })
      }),
      websocketService.subscribe('pipeline_complete', () => {
        setPipelineError(null)
      }),
      // New granular progress events
      websocketService.subscribe('shot_generation_started', (payload) => {
        const data = payload as Record<string, unknown>
        usePipelineStore.getState().onShotGenerationStarted({
          shot_id: String(data.shot_id || ''),
          shot_index: Number(data.shot_index ?? 0),
          total_shots: Number(data.total_shots ?? 1),
          phase: String(data.phase || ''),
          label: String(data.label || 'Generating...'),
        })
      }),
      websocketService.subscribe('phase_item_progress', (payload) => {
        const data = payload as Record<string, unknown>
        usePipelineStore.getState().onPhaseItemProgress({
          phase: String(data.phase || ''),
          item_type: String(data.item_type || ''),
          item_id: String(data.item_id || ''),
          item_name: String(data.item_name || ''),
          current_item: Number(data.current_item ?? 0),
          total_items: Number(data.total_items ?? 1),
          status: String(data.status || 'generating'),
        })
      }),
    ]

    return () => {
      unsubscribers.forEach((unsubscribe) => unsubscribe())
      websocketService.disconnect()
    }
  }, [id])

  useEffect(() => {
    if (currentProject) {
      setEditedTitle(currentProject.name)
    }
  }, [currentProject])

  const handleSendMessage = useCallback(
    async (content: string) => {
      try {
        if (id) {
          await sendMessage(content, id)
          return
        }

        if (isCreatingProject) return
        setIsCreatingProject(true)

        const createdProject = await createProject({ name: 'Untitled Project' })

        // Start WebSocket connection immediately before navigate triggers useEffect
        websocketService.connect(createdProject.id)
        navigate(`/project/${createdProject.id}`, { replace: true })

        // Wait for WebSocket to be ready so events aren't missed
        try {
          await websocketService.waitForConnection(5000)
        } catch {
          console.warn('WebSocket not ready before first message — events may be replayed')
        }

        await sendMessage(content, createdProject.id)
      } catch (error) {
        console.error('Failed to send message:', error)
      } finally {
        setIsCreatingProject(false)
      }
    },
    [id, sendMessage, isCreatingProject, createProject, navigate]
  )

  const handleRegenerateMessage = useCallback(
    async (message: Message) => {
      if (!id || message.role !== 'assistant') return
      const messageIndex = messages.findIndex((m) => m.id === message.id)
      if (messageIndex <= 0) return

      const sourceUserMessage = [...messages.slice(0, messageIndex)]
        .reverse()
        .find((m) => m.role === 'user')

      if (!sourceUserMessage?.content) return
      await sendMessage(sourceUserMessage.content, id)
    },
    [id, messages, sendMessage]
  )

  const handleSaveTitle = async () => {
    if (!currentProject || editedTitle.trim() === '') return
    if (editedTitle !== currentProject.name) {
      await updateProject(currentProject.id, { name: editedTitle.trim() })
    }
    setIsEditingTitle(false)
  }

  const handleCancelEdit = () => {
    setEditedTitle(currentProject?.name || '')
    setIsEditingTitle(false)
  }

  const handleExport = () => {
    if (!id) return
    navigate(`/project/${id}/dashboard`)
  }

  const handleShare = useCallback(async () => {
    const shareUrl = window.location.href
    const shareData = {
      title: currentProject?.name || 'Madnis Media Project',
      text: 'Check out this project',
      url: shareUrl,
    }

    if (navigator.share) {
      await navigator.share(shareData)
      return
    }

    await navigator.clipboard.writeText(shareUrl)
  }, [currentProject?.name])

  const briefData = useMemo<CreativeBrief>(() => normalizeCreativeBrief(
    extractCreativeBriefSource(checkpointData, currentProject),
    {
      title: currentProject?.name || 'Untitled project',
      logline: currentProject?.description || 'A new AI generated video concept',
      visualStyle: ideaDocument?.tone || 'cinematic',
      duration: ideaDocument?.duration || '60s',
    },
  ), [checkpointData, currentProject, ideaDocument?.tone, ideaDocument?.duration])

  const scriptData = useMemo<Script>(() => ({
    title: ideaDocument?.title || currentProject?.name || 'Untitled project',
    logline: ideaDocument?.logline || 'Script under review',
    acts: [
      {
        id: 'act-1',
        number: 1,
        title: 'Main Sequence',
        description: 'Generated script structure',
        scenes: [
          {
            id: 'scene-1',
            number: 1,
            title: 'Opening',
            location: 'Generated set',
            timeOfDay: 'Day',
            shots: [
              {
                id: 'shot-1',
                number: 1,
                description: ideaDocument?.synopsis || 'Generated shot',
                duration: '00:05',
              },
            ],
          },
        ],
      },
    ],
  }), [ideaDocument, currentProject?.name])

  const checkpointAssets = useMemo<CheckpointAsset[]>(() => (
    assets.map((asset) => ({
      id: asset.id,
      name: String(asset.metadata?.name || asset.type || 'Asset'),
      type: asset.metadata?.character_id
        ? 'character'
        : asset.metadata?.location_id
          ? 'location'
          : 'prop',
      thumbnail: asset.thumbnail_url || asset.url || '',
      status: asset.metadata?.status === 'approved' || asset.metadata?.status === 'complete'
        ? 'approved'
        : asset.metadata?.status === 'failed'
          ? 'failed'
          : asset.metadata?.status === 'generating'
            ? 'generating'
            : 'pending',
      prompt: String(asset.metadata?.prompt || ''),
    }))
  ), [assets])

  const checkpointPhase = checkpointData?.phase || null
  const checkpointOpen = Boolean(checkpointPhase)

  const handleCheckpointOpen = () => {
    // modal visibility is driven by checkpoint state
  }

  const resolveCheckpoint = async (action: 'approve' | 'respond' | 'reject', data?: Record<string, unknown>) => {
    if (!id) return
    await handleCheckpoint(action, data)
    await fetchStatus(id)
  }

  if (!currentProject && !isNewProjectRoute && (!hasResolvedProjectLookup || projectLoading)) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-[calc(100vh-4rem)]">
          <Spinner size="lg" />
        </div>
      </Layout>
    )
  }

  if (!currentProject && !isNewProjectRoute) {
    return (
      <Layout>
        <div className="flex flex-col items-center justify-center h-[calc(100vh-4rem)]">
          <p className="text-surface-600 dark:text-surface-400 mb-4">Project not found</p>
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
        {/* Sub-header for project-specific actions */}
        <header className="shrink-0 h-14 bg-white dark:bg-dark-surface border-b border-surface-200 dark:border-surface-800 px-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {isEditingTitle ? (
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={editedTitle}
                  onChange={(e) => setEditedTitle(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleSaveTitle()
                    if (e.key === 'Escape') handleCancelEdit()
                  }}
                  className="h-8 px-2 text-sm font-medium bg-surface-50 dark:bg-surface-800 border border-surface-300 dark:border-surface-600 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500"
                  autoFocus
                />
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleSaveTitle}
                  className="h-8 w-8 p-0 text-success-600"
                >
                  <Check className="h-4 w-4" />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleCancelEdit}
                  className="h-8 w-8 p-0 text-surface-500"
                >
                  <X className="h-4 w-4" />
                </Button>
              </div>
            ) : (
              <div className="flex items-center gap-2 group">
                <h1 className="text-base font-semibold text-surface-900 dark:text-surface-100">
                  {currentProject?.name || 'New Project'}
                </h1>
                {currentProject && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setIsEditingTitle(true)}
                    className="h-6 w-6 p-0 opacity-0 group-hover:opacity-100 transition-opacity"
                  >
                    <Pencil className="h-3 w-3" />
                  </Button>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            {currentPhase && (
              <Badge variant="info" size="md">
                {PHASE_LABELS[currentPhase]}
              </Badge>
            )}

            <Button
              variant="ghost"
              size="sm"
              onClick={() => setContextPanelCollapsed(!contextPanelCollapsed)}
              className="text-surface-600 dark:text-surface-400"
            >
              {contextPanelCollapsed ? 'Show Details' : 'Hide Details'}
            </Button>

            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 p-0 text-surface-600 dark:text-surface-400"
            >
              <Settings className="h-4 w-4" />
            </Button>
          </div>
        </header>

        {pipelineError && (
          <div className="shrink-0 border-b border-error-200 bg-error-50 px-4 py-2 text-sm text-error-700 dark:border-error-900 dark:bg-error-950/40 dark:text-error-300">
            {pipelineError}
          </div>
        )}

        <div className="flex-1 flex overflow-hidden min-w-0">
          <div className="flex-1 flex flex-col min-w-0">
            <ChatContainer
              messages={messages}
              isLoading={chatLoading}
              isStreaming={isStreaming}
              onRegenerate={handleRegenerateMessage}
              className="flex-1"
            />

            <div className="shrink-0 p-4 border-t border-surface-200 dark:border-surface-800 bg-white dark:bg-dark-surface">
              <ChatInput
                onSend={handleSendMessage}
                disabled={isStreaming || chatLoading || isCreatingProject}
                placeholder="Describe your video idea..."
                className="max-w-3xl mx-auto"
              />
            </div>
          </div>

          {!contextPanelCollapsed && (
            <div className="w-[40%] max-w-md min-w-[300px] border-l border-surface-200 dark:border-surface-800">
              <ContextSidebar
                phase={currentPhase}
                ideaDocument={ideaDocument}
                assets={assets}
                progress={progress}
                estimatedTime={estimatedTime}
                onExport={handleExport}
                onShare={handleShare}
                checkpointRequired={checkpointOpen}
                checkpointName={checkpointPhase ? PHASE_LABELS[checkpointPhase] : undefined}
                onOpenCheckpoint={handleCheckpointOpen}
                shotProgress={shotProgress}
                currentOperation={currentOperation}
                activityLog={activityLog}
              />
            </div>
          )}
        </div>
      </div>

      <BriefReviewModal
        open={checkpointPhase === PP.IDEATION}
        onClose={() => undefined}
        brief={briefData}
        onApprove={() => {
          void resolveCheckpoint('approve', { notes: 'Brief approved from project workspace' })
        }}
        onStartOver={() => {
          void resolveCheckpoint('respond', {
            edit_instructions: 'Please revise the creative brief based on feedback in project chat.',
            specific_sections: ['logline', 'style', 'characters'],
          })
        }}
      />

      <ScriptReviewModal
        open={checkpointPhase === PP.SCRIPT_GENERATION}
        onClose={() => undefined}
        script={scriptData}
        onApprove={() => {
          void resolveCheckpoint('approve')
        }}
        onRequestChanges={(feedback) => {
          void resolveCheckpoint('respond', { edit_instructions: feedback })
        }}
      />

      <AssetGalleryModal
        open={checkpointPhase === PP.ASSET_GENERATION}
        onClose={() => undefined}
        assets={checkpointAssets}
        onApprove={(assetId) => {
          void resolveCheckpoint('approve', {
            notes: `Approved asset ${assetId}`,
          })
        }}
        onApproveAll={() => {
          void resolveCheckpoint('approve', { notes: 'Assets approved from project workspace' })
        }}
        onRegenerate={(assetId, feedback) => {
          void resolveCheckpoint('reject', {
            asset_ids: [assetId],
            feedback: feedback || 'Please regenerate this asset.',
          })
        }}
        onContinue={() => {
          void resolveCheckpoint('approve', { notes: 'Continue with approved assets' })
        }}
      />
    </Layout>
  )
}

export default ProjectPage