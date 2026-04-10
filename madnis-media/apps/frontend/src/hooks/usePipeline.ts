import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { pipelineService, type BriefEditData } from '@/services/pipelineService'
import { PipelinePhase } from '@madnis-media/shared'
import { toast } from '@/stores/uiStore'
import { ApiClientError } from '@/services/api'
import { websocketService } from '@/services/websocketService'
import { usePipelineStore } from '@/stores/pipelineStore'

function getMutationErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiClientError) {
    return error.message || fallback
  }
  if (error instanceof Error) {
    return error.message || fallback
  }
  return fallback
}

// Query keys
export const pipelineKeys = {
  all: ['pipeline'] as const,
  status: (projectId: string) => [...pipelineKeys.all, 'status', projectId] as const,
  dashboard: (projectId: string) => [...pipelineKeys.all, 'dashboard', projectId] as const,
  prompts: (projectId: string) => [...pipelineKeys.all, 'prompts', projectId] as const,
}

export async function invalidatePipelineQueries(
  queryClient: QueryClient,
  projectId: string
): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) }),
    queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) }),
    queryClient.invalidateQueries({ queryKey: pipelineKeys.prompts(projectId) }),
  ])
}

/** Returns adaptive staleTime and refetchInterval based on WS connection and pipeline activity */
function useAdaptivePollingConfig() {
  const [wsConnected, setWsConnected] = useState(websocketService.getStatus() === 'connected')
  const isRunning = usePipelineStore((s) => s.isRunning)

  useEffect(() => {
    return websocketService.onStatusChange((status) => {
      setWsConnected(status === 'connected')
    })
  }, [])

  if (wsConnected && isRunning) {
    // WS handles real-time updates, poll infrequently as backup
    return { staleTime: 60_000, refetchInterval: false as const }
  }
  if (!wsConnected && isRunning) {
    // No WS — poll aggressively
    return { staleTime: 5_000, refetchInterval: 5_000 }
  }
  // Idle — no need to poll often
  return { staleTime: 120_000, refetchInterval: false as const }
}

// Hook for fetching pipeline status
export function usePipelineStatus(projectId: string | undefined) {
  const polling = useAdaptivePollingConfig()

  return useQuery({
    queryKey: pipelineKeys.status(projectId || ''),
    queryFn: async () => {
      if (!projectId) throw new Error('Project ID is required')
      return pipelineService.getPipelineStatus(projectId)
    },
    enabled: !!projectId,
    staleTime: polling.staleTime,
    refetchInterval: polling.refetchInterval,
    refetchOnWindowFocus: true,
  })
}

// Hook for fetching dashboard data
export function useDashboardData(projectId: string | undefined) {
  return useQuery({
    queryKey: pipelineKeys.dashboard(projectId || ''),
    queryFn: async () => {
      if (!projectId) throw new Error('Project ID is required')
      return pipelineService.getDashboardData(projectId)
    },
    enabled: !!projectId,
    staleTime: 30 * 1000, // 30 seconds
    refetchOnWindowFocus: true,
  })
}

// Hook for fetching prompts
export function usePrompts(projectId: string | undefined) {
  return useQuery({
    queryKey: pipelineKeys.prompts(projectId || ''),
    queryFn: async () => {
      if (!projectId) throw new Error('Project ID is required')
      return pipelineService.getPrompts(projectId)
    },
    enabled: !!projectId,
    staleTime: 60 * 1000, // 1 minute
    refetchOnWindowFocus: false,
  })
}

// Hook for starting pipeline
export function useStartPipeline() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.startPipeline(projectId),
    onSuccess: (_, projectId) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to start pipeline', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for pausing pipeline
export function usePausePipeline() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.pausePipeline(projectId),
    onSuccess: (_, projectId) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to pause pipeline', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for resuming pipeline
export function useResumePipeline() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.resumePipeline(projectId),
    onSuccess: (_, projectId) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to resume pipeline', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for retrying a phase
export function useRetryPhase() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, phase }: { projectId: string; phase: PipelinePhase }) =>
      pipelineService.retryPhase(projectId, phase),
    onSuccess: (_, { projectId }) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to retry phase', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for approving brief
export function useApproveBrief() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.approveBrief(projectId),
    onSuccess: (_, projectId) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to approve brief', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for editing brief
export function useEditBrief() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, changes }: { projectId: string; changes: BriefEditData }) =>
      pipelineService.editBrief(projectId, changes),
    onSuccess: (_, { projectId }) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to save brief changes', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for approving assets
export function useApproveAssets() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, assetIds }: { projectId: string; assetIds: string[] }) =>
      pipelineService.approveAssets(projectId, assetIds),
    onSuccess: (_, { projectId }) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to approve assets', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for regenerating assets
export function useRegenerateAssets() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, assetIds, feedback }: { projectId: string; assetIds: string[]; feedback: string }) =>
      pipelineService.regenerateAssets(projectId, assetIds, feedback),
    onSuccess: (_, { projectId }) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to regenerate assets', getMutationErrorMessage(error, 'Please try again')),
  })
}

export function useContinueStage() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.continueStage(projectId),
    onSuccess: (_, projectId) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to continue to next stage', getMutationErrorMessage(error, 'Please try again')),
  })
}

export function useExtendScope() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, targetStage }: { projectId: string; targetStage: string }) =>
      pipelineService.extendScope(projectId, targetStage),
    onSuccess: (_, { projectId }) => invalidatePipelineQueries(queryClient, projectId),
    onError: (error) => toast.error('Failed to extend pipeline scope', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for updating a prompt
export function useUpdatePrompt() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, promptId, updates }: { projectId: string; promptId: string; updates: { text?: string; negative_prompt?: string; generation_params?: Record<string, unknown>; references?: Record<string, unknown> } }) =>
      pipelineService.updatePrompt(projectId, promptId, updates),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.prompts(projectId) })
    },
    onError: (error) => toast.error('Failed to update prompt', getMutationErrorMessage(error, 'Please try again')),
  })
}

// Hook for regenerating a prompt
export function useRegeneratePrompt() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, promptId, feedback }: { projectId: string; promptId: string; feedback?: string }) =>
      pipelineService.regeneratePrompt(projectId, promptId, feedback),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.prompts(projectId) })
    },
    onError: (error) => toast.error('Failed to regenerate prompt', getMutationErrorMessage(error, 'Please try again')),
  })
}
