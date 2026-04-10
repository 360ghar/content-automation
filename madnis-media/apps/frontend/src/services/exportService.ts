import { api } from './api'

export type ExportFormat = 'mp4' | 'webm' | 'prores'
export type ExportQuality = '1080p' | '2k' | '4k'

export interface ExportOptions {
  format: ExportFormat
  quality: ExportQuality
  include_watermark?: boolean
  frame_rate?: 24 | 30 | 60
}

export interface ExportResponse {
  id: string
  project_id: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  progress: number
  format: ExportFormat
  quality: ExportQuality
  created_at: string
  estimated_completion?: string
}

export interface ExportStatusResponse {
  id: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  progress: number
  download_url?: string
  error_message?: string
  estimated_time_remaining?: number
  file_size?: number
}

interface DownloadResponse {
  download_url: string
  expires_at: string
}

export const exportService = {
  async startExport(projectId: string, options: ExportOptions): Promise<ExportResponse> {
    const payload = await api.post<{
      id: string
      project_id: string
      status: 'pending' | 'generating' | 'complete' | 'failed'
      progress: number
      format: ExportFormat
      resolution: ExportQuality
      created_at: string
    }>(`/projects/${projectId}/exports`, {
      format: options.format === 'prores' ? 'mov' : options.format,
      resolution: options.quality === '2k' ? '1080p' : options.quality,
    })
    return {
      id: payload.id,
      project_id: payload.project_id,
      status:
        payload.status === 'generating'
          ? 'processing'
          : payload.status === 'complete'
            ? 'completed'
            : payload.status,
      progress: payload.progress,
      format: payload.format,
      quality: payload.resolution,
      created_at: payload.created_at,
    }
  },

  async getExportStatus(exportId: string): Promise<ExportStatusResponse> {
    const payload = await api.get<{
      id: string
      status: 'pending' | 'generating' | 'complete' | 'failed'
      progress: number
      output_url?: string | null
      error_message?: string | null
    }>(`/exports/${exportId}/status`)
    return {
      id: payload.id,
      status:
        payload.status === 'generating'
          ? 'processing'
          : payload.status === 'complete'
            ? 'completed'
            : payload.status,
      progress: payload.progress,
      download_url: payload.output_url || undefined,
      error_message: payload.error_message || undefined,
    }
  },

  async downloadExport(exportId: string): Promise<DownloadResponse> {
    const response = await api.fetchResponse(`/exports/${exportId}/download`, {
      method: 'GET',
    })

    if (!response.ok) {
      throw new Error(`Download failed: HTTP ${response.status}`)
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    // Auto-revoke the object URL after 60 seconds to prevent memory leaks
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
    return {
      download_url: url,
      expires_at: new Date(Date.now() + 15 * 60 * 1000).toISOString(),
    }
  },

  /**
   * Export all project assets (prompts, images, videos) as a downloadable zip file.
   * Returns a blob URL that can be used to download the file.
   */
  async exportProject(projectId: string): Promise<string> {
    const response = await api.fetchResponse(`/projects/${projectId}/export-all`, {
      method: 'POST',
    })

    if (!response.ok) {
      throw new Error(`Export failed: HTTP ${response.status}`)
    }

    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    // Auto-revoke the object URL after 60 seconds to prevent memory leaks
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
    return url
  },
}
