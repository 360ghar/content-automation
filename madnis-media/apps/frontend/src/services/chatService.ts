import { API_BASE, api, withAuthHeaders } from './api'
import type { ChatMessage } from '@madnis-media/shared'

interface PaginationParams {
  page?: number
  limit?: number
  before?: string
  after?: string
}

interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
  hasMore: boolean
}

interface SendMessageResponse {
  message: ChatMessage
}

interface StreamMessageOptions {
  onMessage: (chunk: string) => void
  onComplete: (message: ChatMessage) => void
  onError: (error: Error) => void
}

function normalizeMessage(
  projectId: string,
  raw: Record<string, unknown>
): ChatMessage {
  return {
    id: String(raw.id || ''),
    project_id: String(raw.project_id || projectId),
    role: String(raw.role || 'assistant') as ChatMessage['role'],
    content: String(raw.content || ''),
    created_at: String(raw.created_at || raw.timestamp || new Date().toISOString()),
  }
}

export const chatService = {
  async getMessages(
    projectId: string, 
    pagination?: PaginationParams
  ): Promise<PaginatedResponse<ChatMessage>> {
    const payload = await api.get<{
      items: Record<string, unknown>[]
      total: number
      page: number
      page_size: number
    }>(
      `/projects/${projectId}/messages`,
      pagination as Record<string, string | number | boolean | undefined>
    )
    return {
      data: payload.items.map((item) => normalizeMessage(projectId, item)),
      total: payload.total,
      page: payload.page,
      limit: payload.page_size,
      hasMore: payload.page * payload.page_size < payload.total,
    }
  },

  async sendMessage(projectId: string, content: string): Promise<SendMessageResponse> {
    const raw = await api.post<Record<string, unknown>>(`/projects/${projectId}/messages`, { content })
    const message = normalizeMessage(projectId, raw)
    return { message }
  },

  async streamMessage(
    projectId: string, 
    content: string,
    options: StreamMessageOptions
  ): Promise<void> {
    const response = await fetch(`${API_BASE}/projects/${projectId}/messages/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...withAuthHeaders(),
        Accept: 'text/event-stream',
      },
      body: JSON.stringify({ content }),
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ message: 'Stream failed' }))
      options.onError(new Error(error.message || 'Stream failed'))
      return
    }

    const reader = response.body?.getReader()
    if (!reader) {
      options.onError(new Error('No response body'))
      return
    }

    const decoder = new TextDecoder()
    let buffer = ''
    let fullMessage: ChatMessage | null = null

    try {
      for (;;) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6)
            if (data === '[DONE]') {
              if (fullMessage) {
                options.onComplete(fullMessage)
              }
              return
            }

            try {
              const parsed = JSON.parse(data)
              if (parsed.type === 'chunk' || parsed.type === 'content') {
                options.onMessage(parsed.content)
              } else if (parsed.type === 'message') {
                fullMessage = normalizeMessage(projectId, parsed.message)
              }
            } catch {
              // ignore parse errors for partial data
            }
          }
        }
      }
    } catch (error) {
      options.onError(error instanceof Error ? error : new Error('Stream error'))
    }
  },
}
