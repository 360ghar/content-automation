import { API_BASE, api, withAuthHeaders } from './api'
import { AssetType } from '@madnis-media/shared'

export interface AssetFilters {
  type?: AssetType
  status?: 'pending' | 'approved' | 'rejected' | 'regenerating'
  page?: number
  limit?: number
}

interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
}

export interface Asset {
  id: string
  project_id: string
  type: AssetType
  url: string
  thumbnail_url?: string
  status: 'pending' | 'approved' | 'rejected' | 'regenerating'
  metadata: Record<string, unknown>
  created_at: string
  updated_at: string
}

interface UploadResponse {
  asset: Asset
  upload_url: string
}

interface RegenerateResponse {
  task_id: string
  message: string
}

function normalizeStatus(
  status: string
): 'pending' | 'approved' | 'rejected' | 'regenerating' {
  if (status === 'complete' || status === 'completed' || status === 'approved') {
    return 'approved'
  }
  if (status === 'failed' || status === 'rejected') {
    return 'rejected'
  }
  if (status === 'generating' || status === 'regenerating') {
    return 'regenerating'
  }
  return 'pending'
}

function normalizeAsset(raw: Record<string, unknown>): Asset {
  return {
    id: String(raw.id || ''),
    project_id: String(raw.project_id || ''),
    type: String(raw.asset_type || raw.type || 'image') as AssetType,
    url: String(raw.file_url || raw.url || ''),
    thumbnail_url: (raw.thumbnail_url as string | undefined) || undefined,
    status: normalizeStatus(String(raw.status || 'pending')),
    metadata: (raw.metadata as Record<string, unknown>) || {},
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }
}

export const assetService = {
  async getAssets(
    projectId: string, 
    filters?: AssetFilters
  ): Promise<PaginatedResponse<Asset>> {
    const query = filters
      ? {
          asset_type: filters.type,
          status:
            filters.status === 'approved'
              ? 'complete'
              : filters.status === 'regenerating'
                ? 'generating'
                : filters.status,
          page: filters.page,
          page_size: filters.limit,
        }
      : undefined
    const payload = await api.get<{
      items: Record<string, unknown>[]
      total: number
      page: number
      page_size: number
    }>(
      `/projects/${projectId}/assets`,
      query as Record<string, string | number | boolean | undefined>
    )
    return {
      data: payload.items.map(normalizeAsset),
      total: payload.total,
      page: payload.page,
      limit: payload.page_size,
    }
  },

  async getAsset(id: string): Promise<Asset> {
    const payload = await api.get<Record<string, unknown>>(`/assets/${id}`)
    return normalizeAsset(payload)
  },

  async approveAsset(id: string): Promise<Asset> {
    await api.post(`/assets/${id}/approve`, {})
    const payload = await api.get<Record<string, unknown>>(`/assets/${id}`)
    return normalizeAsset(payload)
  },

  async regenerateAsset(id: string, feedback?: string): Promise<RegenerateResponse> {
    const payload = await api.post<{ message: string; data: { asset_id: string } }>(
      `/assets/${id}/regenerate`,
      { reason: feedback }
    )
    return {
      task_id: payload.data.asset_id,
      message: payload.message,
    }
  },

  async uploadAsset(projectId: string, file: File, type: AssetType): Promise<UploadResponse> {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('type', type)

    const response = await fetch(`${API_BASE}/projects/${projectId}/assets/upload`, {
      method: 'POST',
      headers: withAuthHeaders(),
      body: formData,
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ message: 'Upload failed' }))
      throw new Error(error.message || 'Upload failed')
    }

    const payload = (await response.json()) as {
      asset: Record<string, unknown>
      upload_url: string
    }
    return {
      asset: normalizeAsset(payload.asset),
      upload_url: payload.upload_url,
    }
  },

  async replaceAsset(projectId: string, assetId: string, file: File): Promise<Asset> {
    const formData = new FormData()
    formData.append('file', file)

    const response = await fetch(`${API_BASE}/projects/${projectId}/assets/${assetId}/upload`, {
      method: 'POST',
      headers: withAuthHeaders(),
      body: formData,
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ message: 'Asset replacement failed' }))
      throw new Error(error.message || 'Asset replacement failed')
    }

    const payload = (await response.json()) as Record<string, unknown>
    return normalizeAsset(payload)
  },
}
