import { api } from './api'

export interface Shot {
  id: string
  project_id: string
  sequence: number
  description: string
  duration: number
  assets: string[]
  status: 'pending' | 'generating' | 'completed' | 'failed'
  metadata: Record<string, unknown>
  file_url?: string
  thumbnail_url?: string
  video_url?: string
  created_at: string
  updated_at: string
}

interface ShotListResponse {
  data: Shot[]
  total: number
}

function normalizeShot(raw: Record<string, unknown>): Shot {
  const rawStatus = String(raw.status || 'pending')
  const metadata =
    raw.metadata && typeof raw.metadata === 'object'
      ? { ...(raw.metadata as Record<string, unknown>) }
      : {}
  const fileUrl =
    typeof raw.file_url === 'string'
      ? raw.file_url
      : typeof metadata.file_url === 'string'
        ? metadata.file_url
        : undefined
  const thumbnailUrl =
    typeof raw.thumbnail_url === 'string'
      ? raw.thumbnail_url
      : typeof metadata.thumbnail_url === 'string'
        ? metadata.thumbnail_url
        : fileUrl
  const videoUrl =
    typeof raw.video_url === 'string'
      ? raw.video_url
      : typeof metadata.video_url === 'string'
        ? metadata.video_url
        : fileUrl

  return {
    id: String(raw.id || ''),
    project_id: String(raw.project_id || ''),
    sequence: Number(raw.order_index || 0),
    description: String(raw.action_description || ''),
    duration: Number(raw.duration_seconds || 0),
    assets: Array.isArray(raw.assets) ? raw.assets.map(String) : [],
    status:
      rawStatus === 'complete'
        ? 'completed'
        : (rawStatus as Shot['status']),
    metadata: {
      ...metadata,
      ...(fileUrl ? { file_url: fileUrl } : {}),
      ...(thumbnailUrl ? { thumbnail_url: thumbnailUrl } : {}),
      ...(videoUrl ? { video_url: videoUrl } : {}),
    },
    file_url: fileUrl,
    thumbnail_url: thumbnailUrl,
    video_url: videoUrl,
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }
}

export interface UpdateShotData {
  description?: string
  duration?: number
  sequence?: number
}

interface RegenerateResponse {
  task_id: string
  message: string
}

export const shotService = {
  async getShots(projectId: string): Promise<ShotListResponse> {
    const payload = await api.get<{ items: Record<string, unknown>[]; total: number }>(
      `/projects/${projectId}/shots`
    )
    return {
      data: payload.items.map(normalizeShot),
      total: payload.total,
    }
  },

  async getShot(id: string): Promise<Shot> {
    const payload = await api.get<{
      shot: Record<string, unknown>
      project_id: string
      file_url?: string
      thumbnail_url?: string
      created_at: string
      updated_at: string
    }>(`/shots/${id}`)
    return normalizeShot({
      id,
      project_id: payload.project_id,
      action_description: payload.shot.action_description,
      duration_seconds: payload.shot.duration_seconds,
      order_index: payload.shot.order_index,
      status: payload.shot.status,
      file_url: payload.file_url,
      thumbnail_url: payload.thumbnail_url,
      metadata: {
        file_url: payload.file_url,
        thumbnail_url: payload.thumbnail_url,
      },
      created_at: payload.created_at,
      updated_at: payload.updated_at,
    })
  },

  async updateShot(id: string, data: UpdateShotData): Promise<Shot> {
    const payload = await api.patch<Record<string, unknown>>(`/shots/${id}`, {
      action_description: data.description,
      duration_seconds: data.duration,
      order_index: data.sequence,
    })
    return normalizeShot(payload)
  },

  async regenerateShot(id: string): Promise<RegenerateResponse> {
    const payload = await api.post<{ message: string; data: { shot_id: string } }>(
      `/shots/${id}/regenerate`,
      {}
    )
    return {
      task_id: payload.data.shot_id,
      message: payload.message,
    }
  },
}
