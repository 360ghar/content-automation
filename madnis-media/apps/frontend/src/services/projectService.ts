import { api } from './api'
import type { Project, ProjectConfig, ProjectStatus } from '@madnis-media/shared'
import { normalizeProject } from '@/lib/projectNormalization'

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

export interface CreateProjectData {
  name: string
  description?: string
  domain_id?: string
  aspect_ratio?: string
  resolution?: string
  frame_rate?: number
  target_duration?: number | null
  target_stage?: string
  skip_audio?: boolean
  qc_required?: boolean
  require_approval?: boolean
}

export interface UpdateProjectData {
  name?: string
  description?: string
  status?: ProjectStatus
  aspect_ratio?: string
  resolution?: string
  frame_rate?: number
  target_duration?: number | null
  target_stage?: string
  skip_audio?: boolean
  qc_required?: boolean
  require_approval?: boolean
}

export interface ProjectConfigDefaultsResponse {
  config: ProjectConfig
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
  master_script?: {
    characters?: Record<string, { characterId: string; name: string; role: string; description?: string }>
    locations?: Record<string, unknown>
    props?: Record<string, unknown>
    shots?: unknown[]
    metadata?: Record<string, unknown>
    style_guide?: Record<string, unknown>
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
    const baseProject = normalizeProject(payload)
    const masterScriptData = payload.master_script as Record<string, unknown> | undefined

    return {
      ...baseProject,
      master_script: masterScriptData
        ? {
            characters: (masterScriptData.characters as Record<string, { characterId: string; name: string; role: string; description?: string }>) || undefined,
            locations: (masterScriptData.locations as Record<string, unknown>) || undefined,
            props: (masterScriptData.props as Record<string, unknown>) || undefined,
            shots: (masterScriptData.shots as unknown[]) || undefined,
            metadata: (masterScriptData.metadata as Record<string, unknown>) || undefined,
            style_guide: (masterScriptData.style_guide as Record<string, unknown>) || undefined,
          }
        : undefined,
    }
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

  async getDefaultConfig(): Promise<ProjectConfig> {
    const payload = await api.get<ProjectConfigDefaultsResponse>('/projects/default-config')
    return payload.config
  },

  async getProjectStats(id: string): Promise<ProjectStats> {
    return api.get<ProjectStats>(`/projects/${id}/stats`)
  },
}
