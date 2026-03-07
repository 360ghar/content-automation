import { api, unwrapResponseData } from './api'
import { PipelineStatus, PipelinePhase } from '@madnis-media/shared'

function unwrapPipelinePayload<T extends Record<string, unknown>>(payload: unknown): T {
  return unwrapResponseData(payload as T | { data: T })
}

export interface PipelineResponse {
  project_id: string
  status: PipelineStatus
  current_phase: PipelinePhase
  progress: number
  phases: Record<string, { status: string; progress: number; error?: string | null }>
  checkpoint_required?: string | null
  error_message?: string | null
  live_generations?: LiveGenerationContract[]
}

export interface LiveGenerationContract {
  key: string
  phase: string
  item_type: string
  item_id: string
  item_name: string
  status: string
  progress: number
  prompt_text?: string | null
  stream_text?: string | null
  output_url?: string | null
  thumbnail_url?: string | null
  metadata?: Record<string, unknown>
  started_at?: string | null
  updated_at?: string | null
  shot_id?: string | null
  shot_index?: number | null
  total_shots?: number | null
  label?: string | null
}

export interface DashboardData {
  pipeline: PipelineResponse
  phases: {
    phase: PipelinePhase
    status:
      | 'pending'
      | 'running'
      | 'completed'
      | 'failed'
      | 'paused'
      | 'checkpoint'
      | 'stage_complete'
      | 'scope_reached'
    progress: number
    started_at?: string
    completed_at?: string
  }[]
  recent_activity: {
    id: string
    type: string
    message: string
    timestamp: string
  }[]
  metrics: {
    total_assets: number
    approved_assets: number
    total_shots: number
    completed_shots: number
    estimated_completion?: string
  }
}

interface BriefApprovalResponse {
  approved: boolean
  notes?: string
  pipeline: PipelineResponse
}

export interface BriefEditData {
  title?: string
  logline?: string
  synopsis?: string
  target_audience?: string[]
  key_themes?: string[]
  tone?: string
  duration?: string
  format?: string
}

interface AssetApprovalResponse {
  approved: boolean
  notes?: string
  pipeline: PipelineResponse
}

interface RegenerateResponse {
  asset_ids: string[]
  message: string
  pipeline: PipelineResponse
}

export interface PromptContract {
  id: string
  shot_id: string
  text: string
  negative_prompt?: string | null
  generation_params: Record<string, unknown>
  references: Record<string, unknown>
  updated_at?: string | null
  prompt_type?: string | null
  phase?: string | null
  entity_id?: string | null
  entity_type?: string | null
  editable?: boolean
}

interface PromptListResponse {
  items: PromptContract[]
  total: number
}

export const pipelineService = {
  async startPipeline(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/start`)
    const payload = unwrapPipelinePayload<{ pipeline?: PipelineResponse }>(res)
    if (!payload.pipeline) {
      throw new Error('Missing pipeline payload')
    }
    return payload.pipeline
  },

  async pausePipeline(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/pause`)
    const payload = unwrapPipelinePayload<{ pipeline?: PipelineResponse }>(res)
    if (!payload.pipeline) {
      throw new Error('Missing pipeline payload')
    }
    return payload.pipeline
  },

  async resumePipeline(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/resume`)
    const payload = unwrapPipelinePayload<{ pipeline?: PipelineResponse }>(res)
    if (!payload.pipeline) {
      throw new Error('Missing pipeline payload')
    }
    return payload.pipeline
  },

  async getPipelineStatus(projectId: string): Promise<PipelineResponse> {
    return api.get<PipelineResponse>(`/projects/${projectId}/pipeline/status`)
  },

  async retryPhase(projectId: string, phase: PipelinePhase): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/retry`, { phase })
    const payload = unwrapPipelinePayload<{ pipeline?: PipelineResponse }>(res)
    if (!payload.pipeline) {
      throw new Error('Missing pipeline payload')
    }
    return payload.pipeline
  },

  async approveBrief(projectId: string): Promise<BriefApprovalResponse> {
    const res = await api.post<unknown>(
      `/projects/${projectId}/pipeline/brief/approve`,
      {}
    )
    const payload = unwrapPipelinePayload<{
      approved: boolean
      notes?: string
      pipeline: PipelineResponse
    }>(res)
    return { approved: payload.approved, notes: payload.notes, pipeline: payload.pipeline }
  },

  async editBrief(projectId: string, changes: BriefEditData): Promise<BriefApprovalResponse> {
    const specificSections = Object.keys(changes).filter(Boolean)
    const editInstructions = Object.entries(changes)
      .map(([key, value]) => `${key}: ${JSON.stringify(value)}`)
      .join('\n')

    const res = await api.patch<unknown>(`/projects/${projectId}/pipeline/brief`, {
      edit_instructions: editInstructions || 'Please revise the creative brief.',
      specific_sections: specificSections,
    })
    const payload = unwrapPipelinePayload<{
      edit_instructions: string
      specific_sections?: string[]
      pipeline: PipelineResponse
    }>(res)
    return {
      approved: false,
      pipeline: payload.pipeline,
    }
  },

  async approveAssets(projectId: string, assetIds: string[]): Promise<AssetApprovalResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/assets/approve`, {
      asset_ids: assetIds 
    })
    const payload = unwrapPipelinePayload<{
      approved: boolean
      notes?: string
      pipeline: PipelineResponse
    }>(res)
    return { approved: payload.approved, notes: payload.notes, pipeline: payload.pipeline }
  },

  async regenerateAssets(
    projectId: string, 
    assetIds: string[], 
    feedback: string
  ): Promise<RegenerateResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/assets/regenerate`, {
      asset_ids: assetIds,
      feedback 
    })
    const payload = unwrapPipelinePayload<{
      message?: string
      asset_ids: string[]
      pipeline: PipelineResponse
    }>(res)
    return {
      message: payload.message || 'Asset regeneration requested',
      asset_ids: payload.asset_ids,
      pipeline: payload.pipeline,
    }
  },

  async getDashboardData(projectId: string): Promise<DashboardData> {
    const [dashboard, pipeline] = await Promise.all([
      api.get<{
        project_id: string
        current_phase: PipelinePhase
        overall_progress: number
        pending_approvals: number
        completed_assets: number
        total_assets: number
        shots_completed: number
        shots_total: number
        estimated_completion?: string
        recent_activity: {
          id?: string
          type?: string
          message?: string
          timestamp?: string
        }[]
      }>(`/projects/${projectId}/dashboard`),
      api.get<PipelineResponse>(`/projects/${projectId}/pipeline/status`),
    ])

    return {
      pipeline,
      phases: Object.entries(pipeline.phases).map(([phase, value]) => ({
        phase: phase as PipelinePhase,
        status: value.status as DashboardData['phases'][number]['status'],
        progress: value.progress,
      })),
      recent_activity: (dashboard.recent_activity || []).map((item, index) => ({
        id: item.id || `activity-${index}`,
        type: item.type || 'system',
        message: item.message || 'Pipeline update',
        timestamp: item.timestamp || new Date().toISOString(),
      })),
      metrics: {
        total_assets: dashboard.total_assets,
        approved_assets: dashboard.completed_assets,
        total_shots: dashboard.shots_total,
        completed_shots: dashboard.shots_completed,
        estimated_completion: dashboard.estimated_completion,
      },
    }
  },

  async getPrompts(projectId: string): Promise<PromptContract[]> {
    const payload = await api.get<PromptListResponse>(`/projects/${projectId}/prompts`)
    return payload.items || []
  },

  async updatePrompt(
    projectId: string,
    promptId: string,
    updates: {
      text?: string
      negative_prompt?: string
      generation_params?: Record<string, unknown>
      references?: Record<string, unknown>
    }
  ): Promise<PromptContract> {
    return api.patch<PromptContract>(`/projects/${projectId}/prompts/${promptId}`, updates)
  },

  async regeneratePrompt(
    projectId: string,
    promptId: string,
    feedback?: string
  ): Promise<{ message: string; prompt: PromptContract }> {
    const payload = await api.post<{ message: string; data: { prompt: PromptContract } }>(
      `/projects/${projectId}/prompts/${promptId}/regenerate`,
      { feedback }
    )

    return {
      message: payload.message,
      prompt: payload.data.prompt,
    }
  },
}
