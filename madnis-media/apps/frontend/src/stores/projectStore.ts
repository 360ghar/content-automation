import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { Project, CreateProjectInput, ProjectStatus } from '@/types'
import { removeById, upsertById } from '@/lib/listState'
import { normalizeProject } from '@/lib/projectNormalization'
import { api } from '@/services'

interface ProjectState {
  projects: Project[]
  isLoading: boolean
  error: string | null
  statusFilter: ProjectStatus | null
  searchQuery: string
  setProjects: (projects: Project[]) => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  createProject: (data: CreateProjectInput) => Promise<Project>
  updateProject: (id: string, data: Partial<Project>) => Promise<Project>
  deleteProject: (id: string) => Promise<void>
  fetchProjects: (options?: { silent?: boolean }) => Promise<void>
  fetchProject: (id: string) => Promise<void>
  setStatusFilter: (status: ProjectStatus | null) => void
  setSearchQuery: (query: string) => void
  getFilteredProjects: () => Project[]
}

export const useProjectStore = create<ProjectState>()(
  devtools(
    (set, get) => ({
      projects: [],
      isLoading: false,
      error: null,
      statusFilter: null,
      searchQuery: '',

      setProjects: (projects) => set({ projects }),
      setLoading: (isLoading) => set({ isLoading }),
      setError: (error) => set({ error }),

      createProject: async (data) => {
        set({ isLoading: true, error: null })
        try {
          const rawProject = await api.post<Record<string, unknown>>('/projects', data)
          const project = normalizeProject(rawProject)
          set((state) => ({
            projects: upsertById(state.projects, project),
            isLoading: false,
          }))

          void get().fetchProjects({ silent: true })
          return project
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to create project',
            isLoading: false,
          })
          throw error
        }
      },

      updateProject: async (id, data) => {
        set({ isLoading: true, error: null })
        try {
          const rawProject = await api.patch<Record<string, unknown>>(`/projects/${id}`, data)
          const project = normalizeProject(rawProject)
          set((state) => ({
            projects: upsertById(state.projects, project),
            isLoading: false,
          }))
          return project
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to update project',
            isLoading: false,
          })
          throw error
        }
      },

      deleteProject: async (id) => {
        set({ isLoading: true, error: null })
        try {
          await api.delete(`/projects/${id}`)
          set((state) => ({
            projects: removeById(state.projects, id),
            isLoading: false,
          }))
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to delete project',
            isLoading: false,
          })
          throw error
        }
      },

      fetchProjects: async (options) => {
        if (!options?.silent) {
          set({ isLoading: true, error: null })
        }
        try {
          const payload = await api.get<{
            items?: Record<string, unknown>[]
            projects?: Record<string, unknown>[]
          }>('/projects')
          const rows = payload.items || payload.projects || []
          set((state) => ({
            projects: rows.map(normalizeProject),
            isLoading: options?.silent ? state.isLoading : false,
          }))
        } catch (error) {
          if (!options?.silent) {
            set({
              error: error instanceof Error ? error.message : 'Failed to fetch projects',
              isLoading: false,
            })
          }
        }
      },

      fetchProject: async (id) => {
        set({ isLoading: true, error: null })
        try {
          const rawProject = await api.get<Record<string, unknown>>(`/projects/${id}`)
          const project = normalizeProject(rawProject)
          set((state) => ({
            projects: upsertById(state.projects, project),
            isLoading: false,
          }))
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch project',
            isLoading: false,
          })
        }
      },

      setStatusFilter: (statusFilter) => set({ statusFilter }),
      setSearchQuery: (searchQuery) => set({ searchQuery }),

      getFilteredProjects: () => {
        const { projects, statusFilter, searchQuery } = get()
        
        return projects.filter((project) => {
          const matchesStatus = !statusFilter || project.status === statusFilter
          const matchesSearch = !searchQuery || 
            project.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
            (project.description?.toLowerCase().includes(searchQuery.toLowerCase()) ?? false)
          
          return matchesStatus && matchesSearch
        })
      },
    }),
    { name: 'ProjectStore' }
  )
)
