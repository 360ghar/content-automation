import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import { generateId } from '@/lib/utils'
import { api } from '@/services/api'
import type { Message, IdeaDocument, ConfidenceScores } from '@/types'

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return Promise.race([
    promise,
    new Promise<never>((_, reject) =>
      setTimeout(() => reject(new Error('Stream read timed out')), ms)
    ),
  ])
}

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

let activeStreamController: AbortController | null = null
let activeStreamToken = 0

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
        if (activeStreamController) {
          activeStreamController.abort()
          activeStreamController = null
        }
        const streamToken = ++activeStreamToken
        const controller = new AbortController()
        activeStreamController = controller

        const userMessage: Message = {
          id: generateId('msg'),
          role: 'user',
          content,
          created_at: new Date().toISOString(),
        }

        set((state) => ({ 
          messages: [...state.messages, userMessage],
          isLoading: true,
          error: null,
        }))

        const assistantMessageId = generateId('msg')
        const assistantMessage: Message = {
          id: assistantMessageId,
          role: 'assistant',
          content: '',
          created_at: new Date().toISOString(),
          isStreaming: true,
          metadata: {},
        }

        set((state) => ({ 
          messages: [...state.messages, assistantMessage],
          isStreaming: true,
        }))

        let reader: ReadableStreamDefaultReader<Uint8Array> | undefined
        try {
          const response = await api.fetchResponse(`/projects/${projectId}/messages/stream`, {
            method: 'POST',
            headers: {
              Accept: 'text/event-stream',
            },
            body: JSON.stringify({ content }),
            signal: controller.signal,
          })

          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`)
          }

          reader = response.body?.getReader()
          const decoder = new TextDecoder()

          if (!reader) {
            throw new Error('No response body')
          }

          let fullContent = ''
          let finalAssistantMessage: Partial<Message> | null = null
          let rafId: number | null = null
          let pendingFlush = false

          const flushContent = () => {
            if (streamToken !== activeStreamToken) return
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

          const processPayload = (rawPayload: string) => {
            if (rawPayload === '[DONE]') {
              return true
            }

            const data = JSON.parse(rawPayload)

            if (data.type === 'content' || typeof data.content === 'string') {
              fullContent += data.content
              scheduleFlush()
            } else if (data.type === 'message' && data.message?.content) {
              fullContent = data.message.content
              finalAssistantMessage = {
                id: typeof data.message.id === 'string' ? data.message.id : assistantMessageId,
                created_at:
                  typeof data.message.created_at === 'string'
                    ? data.message.created_at
                    : new Date().toISOString(),
                metadata:
                  data.message.metadata && typeof data.message.metadata === 'object'
                    ? (data.message.metadata as Record<string, unknown>)
                    : {},
              }
              scheduleFlush()
            } else if (data.type === 'idea_document') {
              set({ ideaDocument: data.document })
            } else if (data.type === 'confidence_scores') {
              set({ confidenceScores: data.scores })
            } else if (data.type === 'done' || data.done === true) {
              return true
            } else if (data.type === 'error') {
              throw new Error(data.message)
            }
            return false
          }

          let streamDone = false
          let buffer = ''
          for (; !streamDone;) {
            const { done, value } = await withTimeout(reader.read(), 30_000)
            if (done) break

            buffer += decoder.decode(value, { stream: true })
            let boundary = buffer.indexOf('\n\n')

            while (boundary >= 0) {
              const eventChunk = buffer.slice(0, boundary)
              buffer = buffer.slice(boundary + 2)
              boundary = buffer.indexOf('\n\n')

              if (!eventChunk.trim()) {
                continue
              }

              const dataLines = eventChunk
                .split('\n')
                .filter((line) => line.startsWith('data:'))
                .map((line) => line.slice(5).trimStart())

              if (dataLines.length === 0) {
                continue
              }

              const rawPayload = dataLines.join('\n')
              try {
                if (processPayload(rawPayload)) {
                  streamDone = true
                  break
                }
              } catch (e) {
                if (e instanceof SyntaxError) {
                  // Keep incomplete payload in buffer for the next network chunk.
                  buffer = `${eventChunk}\n\n${buffer}`
                  break
                }
                throw e
              }
            }
          }

          const finalChunk = decoder.decode()
          if (!streamDone && finalChunk) {
            buffer += finalChunk
          }

          if (!streamDone && buffer.trim()) {
            const dataLines = buffer
              .split('\n')
              .filter((line) => line.startsWith('data:'))
              .map((line) => line.slice(5).trimStart())
            if (dataLines.length > 0) {
              try {
                streamDone = processPayload(dataLines.join('\n'))
              } catch (e) {
                if (!(e instanceof SyntaxError)) {
                  throw e
                }
              }
            }
          }

          if (rafId !== null) {
            cancelAnimationFrame(rafId)
          }

          if (streamToken !== activeStreamToken) {
            return
          }

          set((state) => ({
            messages: state.messages.map((msg) =>
              msg.id === assistantMessageId
                ? {
                    ...msg,
                    ...finalAssistantMessage,
                    content: fullContent,
                    isStreaming: false,
                  }
                : msg
            ),
            isLoading: false,
            isStreaming: false,
          }))
        } catch (error) {
          if (error instanceof DOMException && error.name === 'AbortError') {
            if (streamToken === activeStreamToken) {
              set({ isLoading: false, isStreaming: false })
            }
            return
          }
          if (error instanceof Error && error.message === 'Stream read timed out') {
            if (reader) {
              await reader.cancel()
            }
            if (streamToken !== activeStreamToken) {
              return
            }
            set((state) => ({
              messages: state.messages.map((msg) =>
                msg.id === assistantMessageId
                  ? { ...msg, isStreaming: false }
                  : msg
              ),
              error: 'Response timed out. Try sending your message again.',
              isLoading: false,
              isStreaming: false,
            }))
            return
          }
          if (streamToken !== activeStreamToken) {
            return
          }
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
        } finally {
          if (streamToken === activeStreamToken) {
            activeStreamController = null
          }
        }
      },

      clearMessages: () => {
        activeStreamToken += 1
        if (activeStreamController) {
          activeStreamController.abort()
          activeStreamController = null
        }
        set({
          messages: [],
          ideaDocument: null,
          confidenceScores: null,
          error: null,
          isLoading: false,
          isStreaming: false,
        })
      },
      setIdeaDocument: (ideaDocument) => set({ ideaDocument }),
      setConfidenceScores: (confidenceScores) => set({ confidenceScores }),
    }),
    { name: 'ChatStore' }
  )
)
