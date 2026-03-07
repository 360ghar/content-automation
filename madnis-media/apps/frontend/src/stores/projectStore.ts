import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { Project, CreateProjectInput, ProjectStatus } from '@/types'
import { removeById, upsertById } from '@/lib/listState'
import { api } from '@/services'

interface ProjectState {
  projects: Project[]
  currentProject: Project | null
  isLoading: boolean
  error: string | null
  statusFilter: ProjectStatus | null
  searchQuery: string
  setProjects: (projects: Project[]) => void
  setCurrentProject: (project: Project | null) => void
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

function normalizeProject(raw: Record<string, unknown>): Project {
  const project: Project = {
    id: String(raw.id || ''),
    name: String(raw.name || ''),
    description: (raw.description as string | null) ?? null,
    status: String(raw.status || 'draft') as Project['status'],
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }

  if (typeof raw.thumbnail_url === 'string' && raw.thumbnail_url) {
    project.thumbnail_url = raw.thumbnail_url
  }

  if (typeof raw.shots_count === 'number') {
    project.shots_count = raw.shots_count
  }

  if (typeof raw.assets_count === 'number') {
    project.assets_count = raw.assets_count
  }

  if (raw.master_script && typeof raw.master_script === 'object') {
    project.master_script = raw.master_script as Project['master_script']
  }

  return project
}

export const useProjectStore = create<ProjectState>()(
  devtools(
    (set, get) => ({
      projects: [],
      currentProject: null,
      isLoading: false,
      error: null,
      statusFilter: null,
      searchQuery: '',

      setProjects: (projects) => set({ projects }),
      setCurrentProject: (currentProject) => set({ currentProject }),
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
            currentProject:
              state.currentProject?.id === id
                ? { ...state.currentProject, ...project }
                : state.currentProject,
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
            currentProject: state.currentProject?.id === id ? null : state.currentProject,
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
            currentProject: project,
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
