import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { Message, IdeaDocument, ConfidenceScores } from '@/types'

interface ChatState {
  messages: Message[]
  isLoading: boolean
  isStreaming: boolean
  error: string | null
  ideaDocument: IdeaDocument | null
  confidenceScores: ConfidenceScores | null
  setMessages: (messages: Message[]) => void
  addMessage: (message: Message) => void
  updateMessage: (id: string, content: string) => void
  setLoading: (loading: boolean) => void
  setStreaming: (streaming: boolean) => void
  setError: (error: string | null) => void
  sendMessage: (content: string, projectId: string) => Promise<void>
  clearMessages: () => void
  setIdeaDocument: (doc: IdeaDocument | null) => void
  setConfidenceScores: (scores: ConfidenceScores | null) => void
}

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:3000/api'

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

function generateId(): string {
  return `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
}

export const useChatStore = create<ChatState>()(
  devtools(
    (set) => ({
      messages: [],
      isLoading: false,
      isStreaming: false,
      error: null,
      ideaDocument: null,
      confidenceScores: null,

      setMessages: (messages) => set({ messages }),
      addMessage: (message) => set((state) => ({ 
        messages: [...state.messages, message] 
      })),
      updateMessage: (id, content) => set((state) => ({
        messages: state.messages.map((msg) => 
          msg.id === id ? { ...msg, content } : msg
        ),
      })),
      setLoading: (isLoading) => set({ isLoading }),
      setStreaming: (isStreaming) => set({ isStreaming }),
      setError: (error) => set({ error }),

      sendMessage: async (content, projectId) => {
        const userMessage: Message = {
          id: generateId(),
          role: 'user',
          content,
          created_at: new Date().toISOString(),
        }

        set((state) => ({ 
          messages: [...state.messages, userMessage],
          isLoading: true,
          error: null,
        }))

        const assistantMessageId = generateId()
        const assistantMessage: Message = {
          id: assistantMessageId,
          role: 'assistant',
          content: '',
          created_at: new Date().toISOString(),
          isStreaming: true,
        }

        set((state) => ({ 
          messages: [...state.messages, assistantMessage],
          isStreaming: true,
        }))

        try {
          const response = await fetch(`${API_BASE}/projects/${projectId}/messages/stream`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              Authorization: `Bearer ${getAuthToken()}`,
            },
            body: JSON.stringify({ content }),
          })

          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`)
          }

          const reader = response.body?.getReader()
          const decoder = new TextDecoder()

          if (!reader) {
            throw new Error('No response body')
          }

          let fullContent = ''
          let rafId: number | null = null
          let pendingFlush = false

          const flushContent = () => {
            pendingFlush = false
            rafId = null
            set((state) => ({
              messages: state.messages.map((msg) =>
                msg.id === assistantMessageId
                  ? { ...msg, content: fullContent }
                  : msg
              ),
            }))
          }

          const scheduleFlush = () => {
            if (!pendingFlush) {
              pendingFlush = true
              rafId = requestAnimationFrame(flushContent)
            }
          }

          let streamDone = false
          for (; !streamDone;) {
            const { done, value } = await reader.read()
            if (done) break

            const chunk = decoder.decode(value, { stream: true })
            const lines = chunk.split('\n')

            for (const line of lines) {
              if (line.startsWith('data: ')) {
                try {
                  const raw = line.slice(6)
                  if (raw === '[DONE]') {
                    streamDone = true
                    break
                  }
                  const data = JSON.parse(raw)

                  if (data.type === 'content' || typeof data.content === 'string') {
                    fullContent += data.content
                    scheduleFlush()
                  } else if (data.type === 'message' && data.message?.content) {
                    fullContent = data.message.content
                  } else if (data.type === 'idea_document') {
                    set({ ideaDocument: data.document })
                  } else if (data.type === 'confidence_scores') {
                    set({ confidenceScores: data.scores })
                  } else if (data.type === 'done' || data.done === true) {
                    streamDone = true
                    break
                  } else if (data.type === 'error') {
                    throw new Error(data.message)
                  }
                } catch (e) {
                  if (e instanceof SyntaxError) continue
                  throw e
                }
              }
            }
          }

          if (rafId !== null) {
            cancelAnimationFrame(rafId)
          }

          set((state) => ({
            messages: state.messages.map((msg) =>
              msg.id === assistantMessageId
                ? { ...msg, content: fullContent, isStreaming: false }
                : msg
            ),
            isLoading: false,
            isStreaming: false,
          }))
        } catch (error) {
          set((state) => ({
            messages: state.messages.map((msg) =>
              msg.id === assistantMessageId
                ? { ...msg, isStreaming: false }
                : msg
            ),
            error: error instanceof Error ? error.message : 'Failed to send message',
            isLoading: false,
            isStreaming: false,
          }))
          throw error
        }
      },

      clearMessages: () => set({ 
        messages: [], 
        ideaDocument: null, 
        confidenceScores: null,
        error: null,
      }),
      setIdeaDocument: (ideaDocument) => set({ ideaDocument }),
      setConfidenceScores: (confidenceScores) => set({ confidenceScores }),
    }),
    { name: 'ChatStore' }
  )
)
