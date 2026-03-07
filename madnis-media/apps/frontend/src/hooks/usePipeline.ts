import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { pipelineService, type BriefEditData } from '@/services/pipelineService'
import { PipelinePhase } from '@madnis-media/shared'

// Query keys
export const pipelineKeys = {
  all: ['pipeline'] as const,
  status: (projectId: string) => [...pipelineKeys.all, 'status', projectId] as const,
  dashboard: (projectId: string) => [...pipelineKeys.all, 'dashboard', projectId] as const,
  prompts: (projectId: string) => [...pipelineKeys.all, 'prompts', projectId] as const,
}

// Hook for fetching pipeline status
export function usePipelineStatus(projectId: string | undefined) {
  return useQuery({
    queryKey: pipelineKeys.status(projectId || ''),
    queryFn: async () => {
      if (!projectId) throw new Error('Project ID is required')
      return pipelineService.getPipelineStatus(projectId)
    },
    enabled: !!projectId,
    staleTime: 30 * 1000, // 30 seconds - pipeline status changes frequently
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
    onSuccess: (_, projectId) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for pausing pipeline
export function usePausePipeline() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.pausePipeline(projectId),
    onSuccess: (_, projectId) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for resuming pipeline
export function useResumePipeline() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.resumePipeline(projectId),
    onSuccess: (_, projectId) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for retrying a phase
export function useRetryPhase() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, phase }: { projectId: string; phase: PipelinePhase }) =>
      pipelineService.retryPhase(projectId, phase),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for approving brief
export function useApproveBrief() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (projectId: string) => pipelineService.approveBrief(projectId),
    onSuccess: (_, projectId) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for editing brief
export function useEditBrief() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, changes }: { projectId: string; changes: BriefEditData }) =>
      pipelineService.editBrief(projectId, changes),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for approving assets
export function useApproveAssets() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, assetIds }: { projectId: string; assetIds: string[] }) =>
      pipelineService.approveAssets(projectId, assetIds),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
  })
}

// Hook for regenerating assets
export function useRegenerateAssets() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, assetIds, feedback }: { projectId: string; assetIds: string[]; feedback: string }) =>
      pipelineService.regenerateAssets(projectId, assetIds, feedback),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: pipelineKeys.status(projectId) })
      queryClient.invalidateQueries({ queryKey: pipelineKeys.dashboard(projectId) })
    },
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
  })
}
