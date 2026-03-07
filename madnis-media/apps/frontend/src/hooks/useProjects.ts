import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { projectService, type CreateProjectData, type UpdateProjectData } from '@/services/projectService'
import type { Project } from '@/types'

// Query keys
export const projectKeys = {
  all: ['projects'] as const,
  lists: () => [...projectKeys.all, 'list'] as const,
  list: (filters: Record<string, unknown>) => [...projectKeys.lists(), filters] as const,
  details: () => [...projectKeys.all, 'detail'] as const,
  detail: (id: string) => [...projectKeys.details(), id] as const,
}

// Hook for fetching all projects
export function useProjects() {
  return useQuery({
    queryKey: projectKeys.lists(),
    queryFn: async () => {
      const response = await projectService.getProjects()
      return response.data
    },
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: false,
  })
}

// Hook for fetching a single project
export function useProject(id: string | undefined) {
  return useQuery({
    queryKey: projectKeys.detail(id || ''),
    queryFn: async () => {
      if (!id) throw new Error('Project ID is required')
      return projectService.getProject(id)
    },
    enabled: !!id,
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: false,
  })
}

// Hook for creating a project
export function useCreateProject() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: CreateProjectData) => projectService.createProject(data),
    onSuccess: (newProject) => {
      // Update projects list cache
      queryClient.setQueryData<Project[]>(projectKeys.lists(), (old) => {
        if (!old) return [newProject]
        return [newProject, ...old]
      })
      // Invalidate to ensure consistency
      queryClient.invalidateQueries({ queryKey: projectKeys.lists() })
    },
  })
}

// Hook for updating a project
export function useUpdateProject() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: UpdateProjectData }) =>
      projectService.updateProject(id, data),
    onSuccess: (updatedProject) => {
      // Update both list and detail caches
      queryClient.setQueryData<Project[]>(projectKeys.lists(), (old) => {
        if (!old) return [updatedProject]
        return old.map((p) => (p.id === updatedProject.id ? updatedProject : p))
      })
      queryClient.setQueryData(projectKeys.detail(updatedProject.id), updatedProject)
    },
  })
}

// Hook for deleting a project
export function useDeleteProject() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => projectService.deleteProject(id),
    onSuccess: (_, deletedId) => {
      // Remove from list cache
      queryClient.setQueryData<Project[]>(projectKeys.lists(), (old) => {
        if (!old) return []
        return old.filter((p) => p.id !== deletedId)
      })
      // Remove detail cache
      queryClient.removeQueries({ queryKey: projectKeys.detail(deletedId) })
    },
  })
}
