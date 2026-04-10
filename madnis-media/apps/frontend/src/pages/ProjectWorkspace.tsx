import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { PipelineStatus } from '@madnis-media/shared'

import { ProjectSetupForm } from '../components/dashboard'
import { Card, CardBody, CardHeader } from '../components/ui/Card'
import { UnifiedGenerationWorkspace } from '../components/project/UnifiedGenerationWorkspace'
import { Layout } from '../components/layout/Layout'
import type { ArtifactInspectorSelection } from '@/features/pipeline/model/types'
import { Button } from '../components/ui/Button'
import { InlineEditModal } from '../components/ui/InlineEditModal'
import { ErrorBanner } from '../components/pipeline/ErrorBanner'
import { Spinner } from '../components/ui/Spinner'
import { useProjectStore } from '../stores/projectStore'
import { useChatStore } from '../stores/chatStore'
import { usePipelineStore } from '../stores/pipelineStore'
import { usePipelineChatStore } from '../stores/pipelineChatStore'
import { toast } from '../stores/uiStore'
import { showUndoableToast } from '../components/ui/Toast'
import { websocketService } from '../services/websocketService'
import { assetKeys } from '../hooks/useAssets'
import { pipelineKeys, usePausePipeline, useResumePipeline } from '../hooks/usePipeline'
import { projectKeys } from '../hooks/useProjects'
import type { Project } from '../types'
import { workspaceModeFromPath } from '@/features/workspace/model/state'
import { useProjectWorkspace } from '@/features/workspace/model/useProjectWorkspace'

const EMPTY_PROJECT_NAME = 'New Project'

const ProjectWorkspace: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const mode = workspaceModeFromPath(window.location.pathname)
  const isNewProjectRoute = !id

  const createProject = useProjectStore((state) => state.createProject)

  const liveMessages = useChatStore((state) => state.messages)
  const chatLoading = useChatStore((state) => state.isLoading)
  const isStreaming = useChatStore((state) => state.isStreaming)
  const sendMessage = useChatStore((state) => state.sendMessage)
  const clearMessages = useChatStore((state) => state.clearMessages)
  const setMessages = useChatStore((state) => state.setMessages)

  const handleCheckpoint = usePipelineStore((state) => state.handleCheckpoint)
  const setPipelineProjectId = usePipelineStore((state) => state.setProjectId)
  const resetPipelineStore = usePipelineStore((state) => state.reset)
  const pipelineError = usePipelineStore((s) => s.error)
  const pipelineErrorSeverity = usePipelineStore((s) => s.errorSeverity)

  const pausePipeline = usePausePipeline()
  const resumePipeline = useResumePipeline()

  const [pendingProject, setPendingProject] = useState<Project | null>(null)
  const [isCreatingProject, setIsCreatingProject] = useState(false)
  const [connectionStatus, setConnectionStatus] = useState(websocketService.getStatus())
  const [feedbackModalOpen, setFeedbackModalOpen] = useState(false)

  const pendingCreatedProjectIdRef = useRef<string | null>(null)
  const initializedProjectIdRef = useRef<string | null>(null)
  const hasSeededWelcomeRef = useRef(false)

  useEffect(() => websocketService.onStatusChange(setConnectionStatus), [])

  useEffect(() => {
    setPipelineProjectId(id || null)
  }, [id, setPipelineProjectId])

  useEffect(() => {
    if (!isNewProjectRoute) {
      hasSeededWelcomeRef.current = false
      return
    }

    if (hasSeededWelcomeRef.current) {
      return
    }

    hasSeededWelcomeRef.current = true
    initializedProjectIdRef.current = null
    setPendingProject(null)
    clearMessages()
    setMessages([
      {
        id: `msg_welcome_${Date.now()}`,
        role: 'assistant',
        content: 'Welcome to Madnis Media. Share your video idea and I will help shape it into a production-ready brief.',
        created_at: new Date().toISOString(),
        metadata: {},
      },
    ])
    resetPipelineStore()
  }, [clearMessages, isNewProjectRoute, resetPipelineStore, setMessages])

  useEffect(() => {
    if (!id) {
      return
    }
    if (initializedProjectIdRef.current === id) {
      return
    }

    initializedProjectIdRef.current = id
    const shouldReusePendingConversation = pendingCreatedProjectIdRef.current === id
    pendingCreatedProjectIdRef.current = null

    if (!shouldReusePendingConversation) {
      clearMessages()
    }
    usePipelineStore.getState().reset()
    usePipelineChatStore.getState().reset()
  }, [clearMessages, id])

  const projectOverride =
    pendingProject && (!id || pendingProject.id === id) ? pendingProject : null

  const {
    workspace,
    projectQuery,
    detailsQuery,
    pipelineQuery,
  } = useProjectWorkspace({
    projectId: id,
    mode,
    connectionStatus,
    liveMessages,
    projectOverride,
  })

  const currentProject = workspace.project
  const currentProjectName = currentProject?.name || EMPTY_PROJECT_NAME
  const checkpointPhase = workspace.pipeline?.checkpoint_required || null
  const pipelineStatus = workspace.pipeline?.status || null
  const isPaused = workspace.pipeline?.status === PipelineStatus.PAUSED

  useEffect(() => {
    if (id && projectQuery.data && pendingProject?.id === id) {
      setPendingProject(null)
    }
  }, [id, pendingProject?.id, projectQuery.data])

  const invalidateWorkspaceQueries = useCallback(async () => {
    if (!id) {
      return
    }

    await Promise.all([
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(id) }),
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(id) }),
      queryClient.invalidateQueries({ queryKey: pipelineKeys.prompts(id) }),
      queryClient.invalidateQueries({ queryKey: ['details', 'project', id] }),
      queryClient.invalidateQueries({ queryKey: assetKeys.list(id) }),
      queryClient.invalidateQueries({ queryKey: projectKeys.detail(id) }),
    ])
  }, [id, queryClient])

  const handleSendMessage = useCallback(
    async (content: string) => {
      try {
        if (!id || isCreatingProject) {
          return
        }

        await sendMessage(content, id)
      } catch (error) {
        console.error('Failed to send message:', error)
      }
    },
    [id, isCreatingProject, sendMessage]
  )

  const handleRegenerateMessage = useCallback(
    async (messageId: string) => {
      if (!id) {
        return
      }

      const messageIndex = workspace.messages.findIndex((message) => message.id === messageId)
      if (messageIndex <= 0) {
        return
      }

      const sourceUserMessage = [...workspace.messages.slice(0, messageIndex)]
        .reverse()
        .find((message) => message.role === 'user')

      if (!sourceUserMessage?.content) {
        return
      }

      await sendMessage(sourceUserMessage.content, id)
    },
    [id, sendMessage, workspace.messages]
  )

  const handleShare = useCallback(async () => {
    const shareUrl = window.location.href
    const shareData = {
      title: currentProjectName,
      text: 'Check out this project',
      url: shareUrl,
    }

    if (navigator.share) {
      await navigator.share(shareData)
      return
    }

    await navigator.clipboard.writeText(shareUrl)
  }, [currentProjectName])

  const handleExport = useCallback(() => {
    if (!id) {
      return
    }
    navigate(`/project/${id}/dashboard`)
  }, [id, navigate])

  const handlePauseResume = useCallback(async () => {
    if (!id || !workspace.pipeline) {
      return
    }

    try {
      if (workspace.pipeline.status === PipelineStatus.PAUSED) {
        await resumePipeline.mutateAsync(id)
      } else if (workspace.pipeline.status === PipelineStatus.RUNNING) {
        await pausePipeline.mutateAsync(id)
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to update pipeline state'
      toast.error('Pipeline Error', message)
    }
  }, [id, pausePipeline, resumePipeline, workspace.pipeline])

  const resolveCheckpoint = useCallback(
    async (action: 'approve' | 'respond' | 'reject', data?: Record<string, unknown>) => {
      if (!id) {
        return
      }

      try {
        await handleCheckpoint(action, data)
        await invalidateWorkspaceQueries()
      } catch (error) {
        const message =
          error instanceof Error ? error.message : 'Failed to process checkpoint action'
        toast.error('Checkpoint Error', message)
        throw error
      }
    },
    [handleCheckpoint, id, invalidateWorkspaceQueries]
  )

  const handleApproveCheckpoint = useCallback(() => {
    void resolveCheckpoint('approve')
  }, [resolveCheckpoint])

  const handleRequestCheckpointChanges = useCallback(() => {
    setFeedbackModalOpen(true)
  }, [])

  const handleFeedbackConfirm = useCallback((feedback: string) => {
    if (checkpointPhase === 'asset_generation') {
      const assetIds = (workspace.details?.assets || []).map((asset) => asset.id)
      // Delay rejection with undo opportunity
      showUndoableToast(
        'Assets will be rejected',
        'Regeneration will start in 5 seconds. Click Undo to cancel.',
        () => {
          void resolveCheckpoint('reject', {
            asset_ids: assetIds,
            feedback,
          })
        },
      )
      return
    }

    void resolveCheckpoint('respond', {
      edit_instructions: feedback,
      specific_sections:
        checkpointPhase === 'ideation'
          ? ['logline', 'style', 'characters']
          : undefined,
    })
  }, [checkpointPhase, resolveCheckpoint, workspace.details?.assets])

  const handleOpenInspector = useCallback(
    (selection: ArtifactInspectorSelection) => {
      detailsQuery.selectInspectorItem(selection)
    },
    [detailsQuery]
  )

  const contentLoading =
    !isNewProjectRoute &&
    !currentProject &&
    (projectQuery.isLoading || detailsQuery.isLoading || pipelineQuery.isLoading)

  const contentError = projectQuery.error || detailsQuery.error || pipelineQuery.error

  const projectActionSummary = useMemo(
    () => ({
      isUpdatingPipelineState: pausePipeline.isPending || resumePipeline.isPending,
      isExporting: false,
    }),
    [pausePipeline.isPending, resumePipeline.isPending]
  )

  if (isNewProjectRoute) {
    return (
      <Layout>
        <div className="min-h-[calc(100vh-4rem)] bg-surface-50 dark:bg-surface-950 px-6 py-8">
          <div className="mx-auto max-w-3xl">
            <Card>
              <CardHeader
                title="Set Up Your Project"
                subtitle="Choose the project name and generation settings before you start chatting."
              />
              <CardBody>
                <ProjectSetupForm
                  autoFocusName
                  submitting={isCreatingProject}
                  submitLabel="Create Project"
                  onSubmit={async (values) => {
                    setIsCreatingProject(true)
                    try {
                      const createdProject = await createProject(values)
                      pendingCreatedProjectIdRef.current = createdProject.id
                      setPendingProject(createdProject)
                      queryClient.setQueryData<Project>(projectKeys.detail(createdProject.id), createdProject)
                      queryClient.setQueryData<Project[]>(projectKeys.lists(), (existingProjects) => {
                        const projects = existingProjects || []
                        const remainingProjects = projects.filter((project) => project.id !== createdProject.id)
                        return [createdProject, ...remainingProjects]
                      })
                      navigate(`/project/${createdProject.id}`, { replace: true })
                    } finally {
                      setIsCreatingProject(false)
                    }
                  }}
                />
              </CardBody>
            </Card>
          </div>
        </div>
      </Layout>
    )
  }

  if (contentLoading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-[calc(100vh-4rem)]">
          <Spinner size="lg" />
        </div>
      </Layout>
    )
  }

  if (contentError && !currentProject && !isNewProjectRoute) {
    const message =
      contentError instanceof Error ? contentError.message : 'Failed to load project details.'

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
      {pipelineError && pipelineErrorSeverity && (
        <ErrorBanner
          message={pipelineError}
          severity={pipelineErrorSeverity}
          onDismiss={() => usePipelineStore.getState().setError(null)}
          onRetry={pipelineErrorSeverity === 'fatal' && id ? () => {
            usePipelineStore.getState().setError(null)
            void usePipelineStore.getState().startPipeline(id)
          } : undefined}
          className="mx-4 mt-2"
        />
      )}
      <UnifiedGenerationWorkspace
        projectId={id}
        projectName={currentProjectName}
        workspace={workspace}
        connectionStatus={connectionStatus}
        checkpointPhase={checkpointPhase}
        pipelineStatus={pipelineStatus as PipelineStatus | null}
        isPaused={isPaused}
        isUpdatingPipelineState={projectActionSummary.isUpdatingPipelineState}
        isExporting={projectActionSummary.isExporting}
        isChatBusy={chatLoading || isStreaming || isCreatingProject}
        inspectorSelection={detailsQuery.inspectorSelection}
        isInspectorPinned={detailsQuery.isInspectorPinned}
        onSelectInspectorItem={handleOpenInspector}
        onResumeInspectorAutoFollow={detailsQuery.resumeInspectorAutoFollow}
        onSendMessage={handleSendMessage}
        onRegenerateMessage={handleRegenerateMessage}
        onApproveCheckpoint={handleApproveCheckpoint}
        onRequestCheckpointChanges={handleRequestCheckpointChanges}
        onPauseResume={() => {
          void handlePauseResume()
        }}
        onShare={() => {
          void handleShare()
        }}
        onExport={handleExport}
      />
      <InlineEditModal
        open={feedbackModalOpen}
        onClose={() => setFeedbackModalOpen(false)}
        onConfirm={handleFeedbackConfirm}
        title="Request Changes"
        description="Describe what should change before the pipeline continues."
        placeholder="e.g., Make the character's outfit more colorful, change the camera angle in shot 3..."
        confirmLabel="Submit Feedback"
        rows={5}
      />
    </Layout>
  )
}

export default ProjectWorkspace
