import { api, unwrapResponseData } from './api'
import { PipelineStatus, PipelinePhase } from '@madnis-media/shared'

export interface PipelineResponse {
  project_id: string
  status: PipelineStatus
  current_phase: PipelinePhase
  progress: number
  phases: Record<string, { status: string; progress: number; error?: string | null }>
  checkpoint_required?: string | null
  error_message?: string | null
  live_generations?: LiveGenerationContract[]
  current_stage?: string | null
  completed_stages?: string[]
  scope?: Partial<PipelineScopeContract> | null
  status_revision?: number
}

export interface LiveGenerationContract {
  key: string
  phase: string
  run_id?: string | null
  node_id?: string | null
  sequence?: number | null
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
  visibility?: 'default' | 'debug' | null
}

export interface PipelineScopeContract {
  target_stage: string
  skip_audio: boolean
  aspect_ratio: string
  resolution: string
  frame_rate: number
  target_duration: number | null
  qc_required: boolean
  require_approval: boolean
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

export type PipelineCheckpointAction = 'approve' | 'reject'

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

function unwrapPipelineMutation(payload: unknown): PipelineResponse {
  const data = unwrapResponseData<{ pipeline?: PipelineResponse }>(payload)
  if (!data.pipeline) {
    throw new Error('Missing pipeline payload')
  }
  return data.pipeline
}

function toStringList(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return []
  }
  return value.map(String)
}

function optionalString(value: unknown): string | undefined {
  return typeof value === 'string' && value.trim() ? value : undefined
}

export function normalizePipelineScope(scope: unknown): PipelineScopeContract | null {
  if (!scope || typeof scope !== 'object' || Array.isArray(scope)) {
    return null
  }

  const source = scope as Record<string, unknown>
  if (Object.keys(source).length === 0) {
    return null
  }

  const targetDuration = source.target_duration
  const frameRate = Number(source.frame_rate ?? 24)

  return {
    target_stage: String(source.target_stage ?? 'assembly'),
    skip_audio: Boolean(source.skip_audio),
    aspect_ratio: String(source.aspect_ratio ?? '16:9'),
    resolution: String(source.resolution ?? source.target_resolution ?? '1080p'),
    frame_rate: Number.isFinite(frameRate) ? frameRate : 24,
    target_duration:
      targetDuration == null || targetDuration === ''
        ? null
        : Number.isFinite(Number(targetDuration))
          ? Number(targetDuration)
          : null,
    qc_required: Boolean(source.qc_required),
    require_approval: Boolean(source.require_approval),
  }
}

export const pipelineService = {
  async startPipeline(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/start`)
    return unwrapPipelineMutation(res)
  },

  async pausePipeline(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/pause`)
    return unwrapPipelineMutation(res)
  },

  async resumePipeline(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/resume`)
    return unwrapPipelineMutation(res)
  },

  async getPipelineStatus(projectId: string): Promise<PipelineResponse> {
    return api.get<PipelineResponse>(`/projects/${projectId}/pipeline/status`)
  },

  async retryPhase(projectId: string, phase: PipelinePhase): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/retry`, { phase })
    return unwrapPipelineMutation(res)
  },

  async approveBrief(projectId: string): Promise<BriefApprovalResponse> {
    const res = await api.post<unknown>(
      `/projects/${projectId}/pipeline/brief/approve`,
      {}
    )
    const payload = unwrapResponseData<{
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
    const payload = unwrapResponseData<{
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
    const payload = unwrapResponseData<{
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
    const payload = unwrapResponseData<{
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

  async resolveCheckpointAction(
    projectId: string,
    checkpointPhase: PipelinePhase,
    action: PipelineCheckpointAction,
    data?: Record<string, unknown>
  ): Promise<PipelineResponse> {
    if (checkpointPhase === PipelinePhase.IDEATION) {
      if (action === 'approve') {
        return this.approveBrief(projectId).then((result) => result.pipeline)
      }

      return this.requestBriefEdits(
        projectId,
        optionalString(data?.edit_instructions) || 'Please revise the brief based on feedback.',
        toStringList(data?.specific_sections)
      )
    }

    if (checkpointPhase === PipelinePhase.SCRIPT_GENERATION) {
      if (action === 'approve') {
        return this.resumePipeline(projectId)
      }

      return this.retryPhase(projectId, PipelinePhase.SCRIPT_GENERATION)
    }

    if (action === 'approve') {
      return this.approveAssets(projectId, toStringList(data?.asset_ids)).then(
        (result) => result.pipeline
      )
    }

    return this.regenerateAssets(
      projectId,
      toStringList(data?.asset_ids),
      optionalString(data?.feedback) || optionalString(data?.reason) || ''
    ).then((result) => result.pipeline)
  },

  async requestBriefEdits(
    projectId: string,
    editInstructions: string,
    specificSections: string[] = []
  ): Promise<PipelineResponse> {
    const res = await api.patch<unknown>(`/projects/${projectId}/pipeline/brief`, {
      edit_instructions: editInstructions,
      specific_sections: specificSections,
    })
    return unwrapPipelineMutation(res)
  },

  async continueStage(projectId: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/continue-stage`)
    return unwrapPipelineMutation(res)
  },

  async extendScope(projectId: string, targetStage: string): Promise<PipelineResponse> {
    const res = await api.post<unknown>(`/projects/${projectId}/pipeline/extend-scope`, {
      target_stage: targetStage,
    })
    return unwrapPipelineMutation(res)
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
