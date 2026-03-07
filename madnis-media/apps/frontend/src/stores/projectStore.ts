import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { Project, CreateProjectInput, ProjectStatus } from '@/types'
import { removeById, upsertById } from '@/lib/listState'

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
  updateProject: (id: string, data: Partial<Project>) => Promise<void>
  deleteProject: (id: string) => Promise<void>
  fetchProjects: (options?: { silent?: boolean }) => Promise<void>
  fetchProject: (id: string) => Promise<Project | null>
  setStatusFilter: (status: ProjectStatus | null) => void
  setSearchQuery: (query: string) => void
  getFilteredProjects: () => Project[]
}

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:3000/api'

function normalizeProject(raw: Record<string, unknown>): Project {
  return {
    id: String(raw.id || ''),
    name: String(raw.name || ''),
    description: (raw.description as string | null) ?? null,
    status: String(raw.status || 'draft') as Project['status'],
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
    creative_brief: (raw.creative_brief as Record<string, unknown> | null) ?? null,
    idea_document: (raw.idea_document as Record<string, unknown> | null) ?? null,
    master_script: (raw.master_script as Record<string, unknown> | null) ?? null,
  }
}

async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ message: 'Request failed' }))
    throw new Error(error.message || `HTTP ${response.status}`)
  }

  return response.json()
}

function getAuthToken(): string {
  const stored = localStorage.getItem('auth-storage')
  if (stored) {
    try {
      const parsed = JSON.parse(stored)
      return parsed.state?.session?.access_token || ''
    } catch {
      return ''
    }
  }
  return ''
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
          const rawProject = await apiRequest<Record<string, unknown>>('/projects', {
            method: 'POST',
            body: JSON.stringify(data),
            headers: {
              Authorization: `Bearer ${getAuthToken()}`,
            },
          })
          const project = normalizeProject(rawProject)
          set((state) => ({
            projects: upsertById(state.projects, project),
            currentProject: project,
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
          const rawProject = await apiRequest<Record<string, unknown>>(`/projects/${id}`, {
            method: 'PATCH',
            body: JSON.stringify(data),
            headers: {
              Authorization: `Bearer ${getAuthToken()}`,
            },
          })
          const project = normalizeProject(rawProject)
          set((state) => ({
            projects: upsertById(state.projects, project),
            currentProject: state.currentProject?.id === id ? project : state.currentProject,
            isLoading: false,
          }))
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
          await apiRequest(`/projects/${id}`, {
            method: 'DELETE',
            headers: {
              Authorization: `Bearer ${getAuthToken()}`,
            },
          })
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
          const payload = await apiRequest<{ items?: Record<string, unknown>[]; projects?: Record<string, unknown>[] }>('/projects', {
            headers: {
              Authorization: `Bearer ${getAuthToken()}`,
            },
          })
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
        const existingProject = get().projects.find((project) => project.id === id) ?? null
        set({ currentProject: existingProject, isLoading: true, error: null })
        try {
          const rawProject = await apiRequest<Record<string, unknown>>(`/projects/${id}`, {
            headers: {
              Authorization: `Bearer ${getAuthToken()}`,
            },
          })
          const project = normalizeProject(rawProject)
          set((state) => ({
            currentProject: project,
            projects: upsertById(state.projects, project),
            isLoading: false,
          }))
          return project
        } catch (error) {
          set({
            currentProject: null,
            error: error instanceof Error ? error.message : 'Failed to fetch project',
            isLoading: false,
          })
          return null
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
