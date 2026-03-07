import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { assetService, type AssetFilters } from '@/services/assetService'
import type { AssetType } from '@madnis-media/shared'

// Query keys
export const assetKeys = {
  all: ['assets'] as const,
  lists: () => [...assetKeys.all, 'list'] as const,
  list: (projectId: string, filters?: AssetFilters) =>
    [...assetKeys.lists(), projectId, filters || {}] as const,
  details: () => [...assetKeys.all, 'detail'] as const,
  detail: (id: string) => [...assetKeys.details(), id] as const,
}

// Hook for fetching assets for a project
export function useAssets(projectId: string | undefined, filters?: AssetFilters) {
  return useQuery({
    queryKey: assetKeys.list(projectId || '', filters),
    queryFn: async () => {
      if (!projectId) throw new Error('Project ID is required')
      const response = await assetService.getAssets(projectId, filters)
      return response.data
    },
    enabled: !!projectId,
    staleTime: 30 * 1000, // 30 seconds - assets change frequently during generation
    refetchOnWindowFocus: true,
  })
}

// Hook for fetching a single asset
export function useAsset(id: string | undefined) {
  return useQuery({
    queryKey: assetKeys.detail(id || ''),
    queryFn: async () => {
      if (!id) throw new Error('Asset ID is required')
      return assetService.getAsset(id)
    },
    enabled: !!id,
    staleTime: 60 * 1000,
  })
}

// Hook for approving an asset
export function useApproveAsset() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => assetService.approveAsset(id),
    onSuccess: (updatedAsset) => {
      queryClient.setQueryData(assetKeys.detail(updatedAsset.id), updatedAsset)
      queryClient.invalidateQueries({ queryKey: assetKeys.list(updatedAsset.project_id) })
    },
  })
}

// Hook for regenerating an asset
export function useRegenerateAsset() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, feedback }: { id: string; feedback?: string }) =>
      assetService.regenerateAsset(id, feedback),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: assetKeys.detail(id) })
    },
  })
}

// Hook for uploading an asset
export function useUploadAsset() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, file, type }: { projectId: string; file: File; type: AssetType }) =>
      assetService.uploadAsset(projectId, file, type),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: assetKeys.list(projectId) })
    },
  })
}

// Hook for replacing an asset
export function useReplaceAsset() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ projectId, assetId, file }: { projectId: string; assetId: string; file: File }) =>
      assetService.replaceAsset(projectId, assetId, file),
    onSuccess: (updatedAsset) => {
      queryClient.setQueryData(assetKeys.detail(updatedAsset.id), updatedAsset)
      queryClient.invalidateQueries({ queryKey: assetKeys.list(updatedAsset.project_id) })
    },
  })
}
