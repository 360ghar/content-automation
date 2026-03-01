import { api } from './api'
import type { Project, ProjectStatus } from '@madnis-media/shared'

export interface ProjectFilters {
  status?: ProjectStatus
  search?: string
  page?: number
  limit?: number
  sort_by?: 'created_at' | 'updated_at' | 'name'
  sort_order?: 'asc' | 'desc'
}

interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
  totalPages: number
}

function normalizeProject(raw: Record<string, unknown>): Project {
  return {
    id: String(raw.id || ''),
    name: String(raw.name || ''),
    description: (raw.description as string | null) ?? null,
    status: String(raw.status || 'draft') as ProjectStatus,
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }
}

export interface CreateProjectData {
  name: string
  description?: string
  domain_id?: string
}

export interface UpdateProjectData {
  name?: string
  description?: string
  status?: ProjectStatus
}

export interface ProjectStats {
  total_shots: number
  completed_shots: number
  total_assets: number
  approved_assets: number
  duration_seconds: number
  progress_percentage: number
}

export interface ProjectWithDetails extends Project {
  stats?: ProjectStats
  pipeline?: {
    id: string
    status: string
    current_phase: string
  }
}

export const projectService = {
  async getProjects(filters?: ProjectFilters): Promise<PaginatedResponse<Project>> {
    const payload = await api.get<{
      items: Record<string, unknown>[]
      total: number
      page: number
      page_size: number
      pages: number
    }>('/projects', filters as Record<string, string | number | boolean | undefined>)
    return {
      data: payload.items.map(normalizeProject),
      total: payload.total,
      page: payload.page,
      limit: payload.page_size,
      totalPages: payload.pages,
    }
  },

  async getProject(id: string): Promise<ProjectWithDetails> {
    const payload = await api.get<Record<string, unknown>>(`/projects/${id}`)
    return normalizeProject(payload) as ProjectWithDetails
  },

  async createProject(data: CreateProjectData): Promise<Project> {
    const payload = await api.post<Record<string, unknown>>('/projects', data)
    return normalizeProject(payload)
  },

  async updateProject(id: string, data: UpdateProjectData): Promise<Project> {
    const payload = await api.patch<Record<string, unknown>>(`/projects/${id}`, data)
    return normalizeProject(payload)
  },

  async deleteProject(id: string): Promise<void> {
    return api.delete(`/projects/${id}`)
  },

  async duplicateProject(id: string): Promise<Project> {
    const payload = await api.post<Record<string, unknown>>(`/projects/${id}/duplicate`)
    return normalizeProject(payload)
  },

  async getProjectStats(id: string): Promise<ProjectStats> {
    return api.get<ProjectStats>(`/projects/${id}/stats`)
  },
}
