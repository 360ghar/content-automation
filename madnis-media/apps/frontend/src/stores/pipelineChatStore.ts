import { create } from 'zustand'
import { devtools } from 'zustand/middleware'

export interface PipelineChatEntry {
  id: string
  type: 'text_stream' | 'image_skeleton' | 'image_complete' | 'phase_status' | 'stage_complete'
  phase: string
  content: string
  imageUrl?: string
  isStreaming: boolean
  artifactId?: string
  stageData?: { completed: string; next: string | null; canContinue: boolean }
  timestamp: string
}

export interface TextStreamEntryInput {
  artifactId: string
  phase: string
  content: string
  isStreaming?: boolean
  timestamp?: string
}

export function resolveArtifactTextContent(payload: Record<string, unknown>): string {
  const preview = payload.preview_text ?? payload.previewText
  if (typeof preview === 'string' && preview.length > 0) {
    return preview
  }

  const fullText = payload.full_text ?? payload.fullText
  if (typeof fullText === 'string' && fullText.length > 0) {
    return fullText
  }

  const content = payload.content ?? payload.text
  if (typeof content === 'string' && content.length > 0) {
    return content
  }

  return ''
}

interface PipelineChatState {
  entries: PipelineChatEntry[]
  addEntry: (entry: PipelineChatEntry) => void
  upsertTextStreamEntry: (entry: TextStreamEntryInput) => void
  appendDelta: (artifactId: string, delta: string) => void
  completeStream: (artifactId: string) => void
  replaceSkeletonWithImage: (itemId: string, imageUrl: string) => void
  addPhaseStatus: (phase: string, status: string) => void
  addStageComplete: (data: { completed: string; next: string | null; canContinue: boolean }) => void
  reset: () => void
}

export const usePipelineChatStore = create<PipelineChatState>()(
  devtools(
    (set) => ({
      entries: [],

      addEntry: (entry) =>
        set((state) => ({ entries: [...state.entries, entry] })),

      upsertTextStreamEntry: (entry) =>
        set((state) => {
          const timestamp = entry.timestamp || new Date().toISOString()
          const existingIndex = state.entries.findIndex(
            (item) => item.artifactId === entry.artifactId && item.type === 'text_stream'
          )

          if (existingIndex === -1) {
            return {
              entries: [
                ...state.entries,
                {
                  id: `text-${entry.artifactId}-${crypto.randomUUID()}`,
                  type: 'text_stream' as const,
                  phase: entry.phase,
                  content: entry.content,
                  isStreaming: entry.isStreaming ?? true,
                  artifactId: entry.artifactId,
                  timestamp,
                },
              ],
            }
          }

          return {
            entries: state.entries.map((item, index) =>
              index === existingIndex
                ? {
                    ...item,
                    phase: entry.phase,
                    content: entry.content,
                    isStreaming: entry.isStreaming ?? item.isStreaming,
                    timestamp,
                  }
                : item
            ),
          }
        }),

      appendDelta: (artifactId, delta) =>
        set((state) => ({
          entries: state.entries.map((entry) =>
            entry.artifactId === artifactId
              ? { ...entry, content: entry.content + delta }
              : entry
          ),
        })),

      completeStream: (artifactId) =>
        set((state) => ({
          entries: state.entries.map((entry) =>
            entry.artifactId === artifactId
              ? { ...entry, isStreaming: false }
              : entry
          ),
        })),

      replaceSkeletonWithImage: (itemId, imageUrl) =>
        set((state) => ({
          entries: state.entries.map((entry) =>
            entry.artifactId === itemId
              ? { ...entry, type: 'image_complete' as const, imageUrl, isStreaming: false }
              : entry
          ),
        })),

      addPhaseStatus: (phase, status) =>
        set((state) => ({
          entries: [
            ...state.entries,
            {
              id: `phase-${phase}-${crypto.randomUUID()}`,
              type: 'phase_status' as const,
              phase,
              content: status,
              isStreaming: false,
              timestamp: new Date().toISOString(),
            },
          ],
        })),

      addStageComplete: (data) =>
        set((state) => ({
          entries: [
            ...state.entries,
            {
              id: `stage-${data.completed}-${crypto.randomUUID()}`,
              type: 'stage_complete' as const,
              phase: data.completed,
              content: `Stage '${data.completed}' completed`,
              isStreaming: false,
              stageData: data,
              timestamp: new Date().toISOString(),
            },
          ],
        })),

      reset: () => set({ entries: [] }),
    }),
    { name: 'PipelineChatStore' }
  )
)
