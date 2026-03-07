import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useChatStore } from '../stores/chatStore'
import { useProjectStore } from '../stores/projectStore'
import { usePipelineStore } from '../stores/pipelineStore'
import { useAssets, usePipelineRealtime, useProject, usePipelineStatus } from '../hooks'
import { pipelineKeys } from '../hooks/usePipeline'
import { projectKeys } from '../hooks/useProjects'
import { websocketService } from '../services/websocketService'
import { chatService } from '../services/chatService'
import { assetKeys } from '../hooks/useAssets'
import { toast } from '../stores/uiStore'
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
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { Spinner } from '../components/ui/Spinner'
import { Settings, Pencil, Check, X } from 'lucide-react'
import { PipelinePhase as PP } from '@madnis-media/shared'
import type { Message, PipelinePhase, CharacterDefinition, Project } from '../types'
import {
  shouldClearCheckpoint,
  shouldResetPipelineProjectId,
  shouldSeedWelcomeConversation,
  shouldSyncCurrentProject,
  shouldSyncEditedTitle,
} from './projectPageState'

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
  const queryClient = useQueryClient()
  const isNewProjectRoute = !id

  const projectLoading = useProjectStore((state) => state.isLoading)
  const createProject = useProjectStore((state) => state.createProject)
  const updateProject = useProjectStore((state) => state.updateProject)
  const setCurrentProject = useProjectStore((state) => state.setCurrentProject)
  const storedCurrentProject = useProjectStore((state) => state.currentProject)

  // Use React Query for data fetching - provides automatic deduplication
  const {
    data: currentProject,
    error: projectQueryError,
    isLoading: isProjectQueryLoading,
  } = useProject(id)
  const {
    data: pipelineStatusData,
    error: pipelineStatusQueryError,
  } = usePipelineStatus(id)
  const { data: projectAssets = [] } = useAssets(id)

  const messages = useChatStore((state) => state.messages)
  const chatLoading = useChatStore((state) => state.isLoading)
  const isStreaming = useChatStore((state) => state.isStreaming)
  const sendMessage = useChatStore((state) => state.sendMessage)
  const ideaDocument = useChatStore((state) => state.ideaDocument)
  const clearMessages = useChatStore((state) => state.clearMessages)
  const setMessages = useChatStore((state) => state.setMessages)

  const checkpointData = usePipelineStore((state) => state.checkpointData)
  const handleCheckpoint = usePipelineStore((state) => state.handleCheckpoint)
  const setProjectId = usePipelineStore((state) => state.setProjectId)
  const reset = usePipelineStore((state) => state.reset)
  const pipelineProjectId = usePipelineStore((state) => state.projectId)

  const pipelineRealtime = usePipelineRealtime(id, pipelineStatusData)
  const pipelineStatusQueryMessage =
    pipelineStatusQueryError instanceof Error
      ? pipelineStatusQueryError.message
      : null
  const currentPhase = (pipelineRealtime.currentPhase ||
    pipelineStatusData?.current_phase ||
    null) as PipelinePhase | null
  const progress = pipelineRealtime.progress
  const estimatedTime = pipelineRealtime.estimatedTimeRemaining
  const pipelineError = pipelineRealtime.pipelineError
  const shotProgress = pipelineRealtime.shotProgress
  const currentOperation = pipelineRealtime.currentOperation
  const activityLog = pipelineRealtime.activityLog
  const assets = projectAssets

  const [isEditingTitle, setIsEditingTitle] = useState(false)
  const [editedTitle, setEditedTitle] = useState('')
  const [contextPanelCollapsed, setContextPanelCollapsed] = useState(false)
  const [isCreatingProject, setIsCreatingProject] = useState(false)
  const pendingCreatedProjectIdRef = useRef<string | null>(null)
  const initializedProjectIdRef = useRef<string | null>(null)
  const hasSeededWelcomeRef = useRef(false)
  const latestPhaseRef = useRef<PipelinePhase | null>(null)
  const latestProgressRef = useRef(0)
  const latestAssetsRef = useRef(assets)
  const latestCheckpointPhaseRef = useRef<PipelinePhase | null>(checkpointData?.phase || null)

  useEffect(() => {
    latestPhaseRef.current = currentPhase
  }, [currentPhase])

  useEffect(() => {
    latestProgressRef.current = progress
  }, [progress])

  useEffect(() => {
    latestAssetsRef.current = assets
  }, [assets])

  useEffect(() => {
    latestCheckpointPhaseRef.current = checkpointData?.phase || null
  }, [checkpointData])

  // Sync React Query data to stores for existing component compatibility
  useEffect(() => {
    if (id && currentProject && shouldSyncCurrentProject(currentProject, storedCurrentProject)) {
      setCurrentProject(currentProject)
    }
  }, [currentProject, id, setCurrentProject, storedCurrentProject])

  useEffect(() => {
    const nextProjectId = id || null
    if (shouldResetPipelineProjectId(nextProjectId, pipelineProjectId)) {
      setProjectId(nextProjectId)
    }
  }, [id, pipelineProjectId, setProjectId])

  useEffect(() => {
    if (!isNewProjectRoute) {
      hasSeededWelcomeRef.current = false
      return
    }

    if (!shouldSeedWelcomeConversation(isNewProjectRoute, hasSeededWelcomeRef.current)) {
      return
    }

    hasSeededWelcomeRef.current = true
    initializedProjectIdRef.current = null

    if (storedCurrentProject) {
      setCurrentProject(null)
    }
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
  }, [
    clearMessages,
    isNewProjectRoute,
    reset,
    setCurrentProject,
    setMessages,
    storedCurrentProject,
  ])

  useEffect(() => {
    if (!id) return
    if (initializedProjectIdRef.current === id) return

    initializedProjectIdRef.current = id

    const shouldReusePendingConversation = pendingCreatedProjectIdRef.current === id
    pendingCreatedProjectIdRef.current = null

    if (!shouldReusePendingConversation) {
      clearMessages()
      setMessages([])
    }

    let isCancelled = false
    if (!shouldReusePendingConversation) {
      void (async () => {
        try {
          const history = await chatService.getMessages(id, { page: 1, limit: 100 })
          if (isCancelled) return

          const { messages: currentMessages, isStreaming: chatIsStreaming } = useChatStore.getState()
          if (chatIsStreaming || currentMessages.length > 0) {
            return
          }

          setMessages(
            history.data.map((message) => ({
              id: message.id,
              role:
                message.role === 'assistant'
                  ? 'assistant'
                  : message.role === 'system'
                    ? 'system'
                    : 'user',
              content: message.content,
              created_at: message.created_at,
            }))
          )
        } catch (error) {
          if (isCancelled) return
          console.error('Failed to load chat history:', error)
        }
      })()
    }

    return () => {
      isCancelled = true
    }
  }, [id, clearMessages, setMessages])

  useEffect(() => {
    if (!id) return

    const unsubscribers = [
      websocketService.subscribe('asset_generated', () => {
        void queryClient.invalidateQueries({ queryKey: assetKeys.list(id) })
        void queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) })
      }),
      websocketService.subscribe('shot_video_complete', () => {
        void queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) })
      }),
      websocketService.subscribe('checkpoint_reached', (payload) => {
        const data = payload as Record<string, unknown>
        const phase = String(data.phase || latestPhaseRef.current || PP.IDEATION) as PipelinePhase
        if (latestCheckpointPhaseRef.current !== phase) {
          usePipelineStore.getState().onCheckpointReached({
            phase,
            progress: latestProgressRef.current,
            shots: [],
            assets: latestAssetsRef.current,
            decisions: (data.context as Record<string, unknown>) || {},
            timestamp: new Date().toISOString(),
          })
        }
        void queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) })
      }),
      websocketService.subscribe('pipeline_complete', () => {
        void queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) })
        void queryClient.invalidateQueries({ queryKey: assetKeys.list(id) })
      }),
    ]

    return () => {
      unsubscribers.forEach((unsubscribe) => unsubscribe())
    }
  }, [id, queryClient])

  useEffect(() => {
    const checkpointPhase = (
      pipelineRealtime.checkpointRequired ||
      (pipelineStatusData?.status === 'checkpoint'
        ? pipelineStatusData.checkpoint_required || pipelineStatusData.current_phase || null
        : null)
    ) as PipelinePhase | null

    if (checkpointPhase) {
      if (!checkpointData || checkpointData.phase !== checkpointPhase) {
        usePipelineStore.getState().onCheckpointReached({
          phase: checkpointPhase,
          progress,
          shots: [],
          assets,
          decisions: { source: 'status_poll' },
          timestamp: new Date().toISOString(),
        })
      }
      return
    }

    if (shouldClearCheckpoint(checkpointData?.phase || null, checkpointPhase)) {
      usePipelineStore.setState({ checkpointData: null })
    }
  }, [assets, checkpointData, pipelineRealtime.checkpointRequired, pipelineStatusData, progress])

  useEffect(() => {
    if (currentProject && shouldSyncEditedTitle(currentProject.name, editedTitle)) {
      setEditedTitle(currentProject.name)
    }
  }, [currentProject, editedTitle])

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
        pendingCreatedProjectIdRef.current = createdProject.id
        setCurrentProject(createdProject)
        queryClient.setQueryData<Project>(projectKeys.detail(createdProject.id), createdProject)
        queryClient.setQueryData<Project[]>(projectKeys.lists(), (existingProjects) => {
          const projects = existingProjects || []
          const remainingProjects = projects.filter((project) => project.id !== createdProject.id)
          return [createdProject, ...remainingProjects]
        })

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
    [id, sendMessage, isCreatingProject, createProject, navigate, queryClient, setCurrentProject]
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
      const updatedProject = await updateProject(currentProject.id, { name: editedTitle.trim() })
      queryClient.setQueryData<Project>(projectKeys.detail(updatedProject.id), (existingProject) => ({
        ...(existingProject || currentProject),
        ...updatedProject,
      }))
      queryClient.setQueryData<Project[]>(projectKeys.lists(), (existingProjects) => {
        if (!existingProjects) {
          return [updatedProject]
        }
        return existingProjects.map((project) =>
          project.id === updatedProject.id ? { ...project, ...updatedProject } : project
        )
      })
      void queryClient.invalidateQueries({ queryKey: projectKeys.lists() })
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

  const briefData = useMemo<CreativeBrief>(() => {
    // Extract characters from master_script if available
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
      title: ideaDocument?.title || currentProject?.name || 'Untitled project',
      logline: ideaDocument?.logline || currentProject?.description || 'A new AI generated video concept',
      mainCharacters,
      setting: 'To be refined',
      visualStyle: ideaDocument?.tone || 'cinematic',
      duration: ideaDocument?.duration || '60s',
      technicalSpecs: {
        aspectRatio: '16:9',
        frameRate: '24',
        language: 'English',
        resolution: '1080p',
      },
    }
  }, [ideaDocument, currentProject?.name, currentProject?.description, currentProject?.master_script])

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
      status: asset.status === 'approved'
        ? 'approved'
        : asset.status === 'rejected'
          ? 'failed'
          : asset.status === 'regenerating'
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
    try {
      await handleCheckpoint(action, data)
      await queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) })
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to process checkpoint action'
      toast.error('Checkpoint Error', message)
      throw error
    }
  }

  if ((projectLoading || isProjectQueryLoading) && !currentProject && !isNewProjectRoute) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-[calc(100vh-4rem)]">
          <Spinner size="lg" />
        </div>
      </Layout>
    )
  }

  if (projectQueryError && !currentProject && !isNewProjectRoute) {
    const message =
      projectQueryError instanceof Error
        ? projectQueryError.message
        : 'Failed to load project details.'

    return (
      <Layout>
        <div className="flex h-[calc(100vh-4rem)] flex-col items-center justify-center px-6 text-center">
          <p className="mb-2 text-base font-medium text-error-700 dark:text-error-300">
            Unable to load project
          </p>
          <p className="mb-4 max-w-md text-sm text-surface-600 dark:text-surface-400">
            {message}
          </p>
          <Button variant="primary" onClick={() => navigate('/dashboard')}>
            Back to Dashboard
          </Button>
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

        {!pipelineError && pipelineStatusQueryMessage && id && (
          <div className="shrink-0 border-b border-warning-200 bg-warning-50 px-4 py-2 text-sm text-warning-800 dark:border-warning-900 dark:bg-warning-950/40 dark:text-warning-300">
            Live pipeline status is temporarily unavailable, so progress may be outdated. {pipelineStatusQueryMessage}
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
            asset_ids: [assetId],
          })
        }}
        onApproveAll={(type) => {
          const assetsToApprove = type
            ? checkpointAssets.filter((asset) => asset.type === type)
            : checkpointAssets
          void resolveCheckpoint('approve', {
            notes: 'Assets approved from project workspace',
            asset_ids: assetsToApprove.map((asset) => asset.id),
          })
        }}
        onRegenerate={(assetId, feedback) => {
          void resolveCheckpoint('reject', {
            asset_ids: [assetId],
            feedback: feedback || 'Please regenerate this asset.',
          })
        }}
        onContinue={() => {
          void resolveCheckpoint('approve', {
            notes: 'Continue with approved assets',
            asset_ids: checkpointAssets.map((asset) => asset.id),
          })
        }}
      />
    </Layout>
  )
}

export default ProjectPage
