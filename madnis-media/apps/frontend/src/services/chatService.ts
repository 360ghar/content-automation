import { api } from './api'
import type { ChatMessage } from '@madnis-media/shared'

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return Promise.race([
    promise,
    new Promise<never>((_, reject) =>
      setTimeout(() => reject(new Error('Stream read timed out')), ms)
    ),
  ])
}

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
  signal?: AbortSignal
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
    metadata:
      raw.metadata && typeof raw.metadata === 'object'
        ? (raw.metadata as Record<string, unknown>)
        : undefined,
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
    const response = await api.fetchResponse(`/projects/${projectId}/messages/stream`, {
      method: 'POST',
      headers: {
        Accept: 'text/event-stream',
      },
      body: JSON.stringify({ content }),
      signal: options.signal,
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
    let dataLines: string[] = []

    const processEvent = (eventData: string) => {
      if (eventData === '[DONE]') {
        if (fullMessage) {
          options.onComplete(fullMessage)
        }
        return true // signal done
      }

      try {
        const parsed = JSON.parse(eventData)
        if (parsed.type === 'chunk' || parsed.type === 'content') {
          options.onMessage(parsed.content)
        } else if (parsed.type === 'message') {
          fullMessage = normalizeMessage(projectId, parsed.message)
        }
      } catch {
        // ignore parse errors for partial data
      }
      return false
    }

    try {
      for (;;) {
        const { done, value } = await withTimeout(reader.read(), 30_000)
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            dataLines.push(line.slice(6))
          } else if (line.trim() === '' && dataLines.length > 0) {
            // Blank line = end of SSE event, flush accumulated data lines
            const eventData = dataLines.join('\n')
            dataLines = []
            if (processEvent(eventData)) return
          } else if (!line.startsWith(':') && dataLines.length > 0) {
            // Non-data, non-comment line also flushes
            const eventData = dataLines.join('\n')
            dataLines = []
            if (processEvent(eventData)) return
          }
        }

        // Flush any pending data lines from this chunk (server may not send trailing blank line)
        if (dataLines.length > 0) {
          const eventData = dataLines.join('\n')
          dataLines = []
          if (processEvent(eventData)) return
        }
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        return  // intentional cancellation, not an error
      }
      if (error instanceof Error && error.message === 'Stream read timed out') {
        await reader.cancel()
        options.onError(error)
        return
      }
      options.onError(error instanceof Error ? error : new Error('Stream error'))
    }
  },
}
