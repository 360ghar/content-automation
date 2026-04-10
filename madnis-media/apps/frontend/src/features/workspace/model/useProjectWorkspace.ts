import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'

import { useDashboardData, usePipelineStatus, usePrompts } from '../../../hooks/usePipeline.ts'
import { useProject } from '../../../hooks/useProjects.ts'
import { chatService } from '../../../services/chatService.ts'
import type { Message, Project } from '../../../types/index.ts'
import { useProjectDetails } from '../../pipeline/hooks/useProjectDetails.ts'

import { buildProjectWorkspaceModel } from './state.ts'
import type {
  ProjectWorkspaceMode,
  WorkspaceConnectionStatus,
} from './types.ts'

interface UseProjectWorkspaceOptions {
  projectId?: string
  mode: ProjectWorkspaceMode
  connectionStatus: WorkspaceConnectionStatus
  liveMessages: Message[]
  projectOverride?: Project | null
}

function toWorkspaceMessage(message: Awaited<ReturnType<typeof chatService.getMessages>>['data'][number]): Message {
  return {
    id: message.id,
    role:
      message.role === 'assistant'
        ? 'assistant'
        : message.role === 'system'
          ? 'system'
          : 'user',
    content: message.content,
    created_at: message.created_at,
    metadata: message.metadata,
  }
}

export function useProjectWorkspace({
  projectId,
  mode,
  connectionStatus,
  liveMessages,
  projectOverride,
}: UseProjectWorkspaceOptions) {
  const projectQuery = useProject(projectId)
  const detailsQuery = useProjectDetails(projectId)
  const pipelineQuery = usePipelineStatus(projectId)
  const dashboardQuery = useDashboardData(projectId)
  const promptsQuery = usePrompts(projectId)

  const historyQuery = useQuery({
    queryKey: ['chat', 'history', projectId || ''],
    queryFn: async () => {
      if (!projectId) {
        return []
      }
      const response = await chatService.getMessages(projectId, { page: 1, limit: 200 })
      return response.data.map(toWorkspaceMessage)
    },
    enabled: Boolean(projectId),
    staleTime: 30 * 1000,
    refetchOnWindowFocus: false,
  })

  const messages = useMemo(() => {
    if (liveMessages.length > 0) {
      return liveMessages
    }
    return historyQuery.data || []
  }, [historyQuery.data, liveMessages])

  const project = projectOverride || projectQuery.data || null

  const workspace = useMemo(
    () =>
      buildProjectWorkspaceModel({
        mode,
        connectionStatus,
        project,
        messages,
        details: detailsQuery.data,
        prompts: promptsQuery.data,
        dashboard: dashboardQuery.data,
        pipeline: pipelineQuery.data,
      }),
    [
      connectionStatus,
      dashboardQuery.data,
      detailsQuery.data,
      messages,
      mode,
      pipelineQuery.data,
      project,
      promptsQuery.data,
    ]
  )

  return {
    workspace,
    projectQuery,
    detailsQuery,
    pipelineQuery,
    dashboardQuery,
    promptsQuery,
    historyQuery,
  }
}
