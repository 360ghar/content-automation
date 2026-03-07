import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { shotService, type UpdateShotData } from '@/services/shotService'

// Query keys
export const shotKeys = {
  all: ['shots'] as const,
  lists: () => [...shotKeys.all, 'list'] as const,
  list: (projectId: string) => [...shotKeys.lists(), projectId] as const,
  details: () => [...shotKeys.all, 'detail'] as const,
  detail: (id: string) => [...shotKeys.details(), id] as const,
}

// Hook for fetching shots for a project
export function useShots(projectId: string | undefined) {
  return useQuery({
    queryKey: shotKeys.list(projectId || ''),
    queryFn: async () => {
      if (!projectId) throw new Error('Project ID is required')
      const response = await shotService.getShots(projectId)
      return response.data
    },
    enabled: !!projectId,
    staleTime: 30 * 1000, // 30 seconds - shots change frequently during generation
    refetchOnWindowFocus: true,
  })
}

// Hook for fetching a single shot
export function useShot(id: string | undefined) {
  return useQuery({
    queryKey: shotKeys.detail(id || ''),
    queryFn: async () => {
      if (!id) throw new Error('Shot ID is required')
      return shotService.getShot(id)
    },
    enabled: !!id,
    staleTime: 30 * 1000,
  })
}

// Hook for updating a shot
export function useUpdateShot() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: UpdateShotData }) =>
      shotService.updateShot(id, data),
    onSuccess: (updatedShot) => {
      // Update both list and detail caches
      queryClient.setQueryData(shotKeys.detail(updatedShot.id), updatedShot)
      queryClient.invalidateQueries({ queryKey: shotKeys.list(updatedShot.project_id) })
    },
  })
}

// Hook for regenerating a shot
export function useRegenerateShot() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => shotService.regenerateShot(id),
    onSuccess: (_, id) => {
      // Invalidate the shot detail to trigger refetch
      queryClient.invalidateQueries({ queryKey: shotKeys.detail(id) })
      // Note: list invalidation happens via WebSocket or we could optimistically update
    },
  })
}
