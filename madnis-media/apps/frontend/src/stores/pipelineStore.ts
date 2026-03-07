import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import { API_BASE, withAuthHeaders } from '@/services/api'
import { upsertById } from '@/lib/listState'
import type {
  Shot,
  Asset,
  ActivityEntry,
  CheckpointData,
  PipelinePhase,
  PipelineStatus as PipelineStatusType,
  ShotProgress,
  CurrentOperation,
} from '@/types'
import { PipelinePhase as PP, PipelineStatus } from '@madnis-media/shared'

interface PipelineState {
  projectId: string | null
  status: PipelineStatusType | null
  currentPhase: PipelinePhase | null
  progress: number
  shots: Shot[]
  assets: Asset[]
  activityLog: ActivityEntry[]
  cost: number
  estimatedTime: number
  isRunning: boolean
  isPaused: boolean
  checkpointData: CheckpointData | null
  error: string | null
  // New state for granular progress tracking
  shotProgress: Record<string, ShotProgress>
  currentOperation: CurrentOperation | null
  // Existing actions
  setStatus: (status: PipelineStatusType | null) => void
  setProgress: (progress: number) => void
  setError: (error: string | null) => void
  addActivity: (entry: Omit<ActivityEntry, 'id' | 'timestamp'>) => void
  startPipeline: (projectId: string) => Promise<void>
  pausePipeline: () => Promise<void>
  resumePipeline: () => Promise<void>
  handleCheckpoint: (action: string, data?: unknown) => Promise<void>
  fetchStatus: (projectId: string) => Promise<void>
  onPhaseChange: (phase: PipelinePhase) => void
  onProgressUpdate: (progress: number) => void
  onAssetGenerated: (asset: Asset) => void
  onShotComplete: (shot: Shot) => void
  onCostUpdated: (cost: number) => void
  onTimeEstimateUpdated: (seconds: number) => void
  onCheckpointReached: (data: CheckpointData) => void
  reset: () => void
  // New actions for granular progress
  onShotProgressUpdate: (shotId: string, status: Partial<ShotProgress>) => void
  onCurrentOperationUpdate: (operation: CurrentOperation | null) => void
  onShotGenerationStarted: (payload: { shot_id: string; shot_index: number; total_shots: number; phase: string; label: string }) => void
  onPhaseItemProgress: (payload: { phase: string; item_type: string; item_id: string; item_name: string; current_item: number; total_items: number; status: string }) => void
}

function generateId(): string {
  return `${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
}

const PHASE_ORDER = [
  'ideation',
  'script_generation',
  'asset_generation',
  'shot_prompt_building',
  'frame_generation',
  'video_generation',
  'audio_production',
  'assembly_export',
]

function normalizePhase(value: unknown): PipelinePhase | null {
  const phase = String(value || '')
  return (PHASE_ORDER as string[]).includes(phase) ? (phase as PipelinePhase) : null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function resolveCheckpointPhase(pipeline: {
  status?: unknown
  checkpoint_required?: unknown
  current_phase?: unknown
}): PipelinePhase | null {
  if (pipeline.status !== PipelineStatus.CHECKPOINT) {
    return null
  }

  return normalizePhase(pipeline.checkpoint_required ?? pipeline.current_phase)
}

function buildCheckpointData(
  checkpointPhase: PipelinePhase | null,
  progress: number,
  state: Pick<PipelineState, 'checkpointData' | 'shots' | 'assets'>,
  rawCheckpointData?: unknown,
): CheckpointData | null {
  if (!checkpointPhase) {
    return null
  }

  const existing = state.checkpointData
  const decisions = isRecord(rawCheckpointData)
    ? rawCheckpointData
    : existing?.phase === checkpointPhase
      ? existing.decisions
      : {}

  if (existing?.phase === checkpointPhase) {
    return {
      ...existing,
      progress,
      shots: state.shots.length > 0 ? state.shots : existing.shots,
      assets: state.assets.length > 0 ? state.assets : existing.assets,
      decisions,
    }
  }

  return {
    phase: checkpointPhase,
    progress,
    shots: state.shots,
    assets: state.assets,
    decisions,
    timestamp: new Date().toISOString(),
  }
}

const initialState = {
  projectId: null,
  status: null,
  currentPhase: null,
  progress: 0,
  shots: [],
  assets: [],
  activityLog: [],
  cost: 0,
  estimatedTime: 0,
  isRunning: false,
  isPaused: false,
  checkpointData: null,
  error: null,
  shotProgress: {},
  currentOperation: null,
}

export const usePipelineStore = create<PipelineState>()(
  devtools(
    (set, get) => ({
      ...initialState,

      setStatus: (status) => set({ status }),
      setProgress: (progress) => set({ progress }),
      setError: (error) => set({ error }),

      addActivity: (entry) => {
        const activityEntry: ActivityEntry = {
          id: generateId(),
          ...entry,
          timestamp: new Date().toISOString(),
        }
        set((state) => ({
          activityLog: [activityEntry, ...state.activityLog].slice(0, 100),
        }))
      },

      startPipeline: async (projectId) => {
        set({ error: null, projectId })
        try {
          const response = await fetch(`${API_BASE}/projects/${projectId}/pipeline/start`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              ...withAuthHeaders(),
            },
          })

          if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Failed to start pipeline' }))
            throw new Error(error.detail || error.message || `HTTP ${response.status}`)
          }

          const payload = await response.json()
          const pipeline = payload.data?.pipeline
          const rawProgress = pipeline?.progress ?? 0
          const progress = rawProgress <= 1 ? rawProgress * 100 : rawProgress
          const nextPhase = normalizePhase(pipeline?.current_phase || payload.data?.phase)
          
          set({
            status: (pipeline?.status || PipelineStatus.RUNNING) as PipelineStatusType,
            currentPhase: nextPhase,
            progress,
            isRunning: (pipeline?.status || PipelineStatus.RUNNING) === PipelineStatus.RUNNING,
            isPaused: (pipeline?.status || PipelineStatus.RUNNING) === PipelineStatus.PAUSED,
          })

          get().addActivity({
            type: 'success',
            message: 'Pipeline started successfully',
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to start pipeline'
          set({ error: message })
          get().addActivity({
            type: 'error',
            message,
          })
          throw error
        }
      },

      pausePipeline: async () => {
        const { status, projectId } = get()
        if (!projectId || status !== PipelineStatus.RUNNING) return

        try {
          const response = await fetch(`${API_BASE}/projects/${projectId}/pipeline/pause`, {
            method: 'POST',
            headers: {
              ...withAuthHeaders(),
            },
          })

          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`)
          }

          const payload = await response.json()
          const pipeline = payload.data?.pipeline
          const nextPhase = normalizePhase(pipeline?.current_phase || get().currentPhase)
          set({
            status: (pipeline?.status || PipelineStatus.PAUSED) as PipelineStatusType,
            currentPhase: nextPhase,
            isRunning: false,
            isPaused: true,
          })
          get().addActivity({
            type: 'warning',
            message: 'Pipeline paused',
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to pause pipeline'
          set({ error: message })
          get().addActivity({
            type: 'error',
            message,
          })
          throw error
        }
      },

      resumePipeline: async () => {
        const { isPaused, projectId } = get()
        if (!isPaused || !projectId) return

        try {
          const response = await fetch(`${API_BASE}/projects/${projectId}/pipeline/resume`, {
            method: 'POST',
            headers: {
              ...withAuthHeaders(),
            },
          })

          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`)
          }

          const payload = await response.json()
          const pipeline = payload.data?.pipeline
          const nextPhase = normalizePhase(pipeline?.current_phase || get().currentPhase)
          set({
            status: (pipeline?.status || PipelineStatus.RUNNING) as PipelineStatusType,
            currentPhase: nextPhase,
            isRunning: true,
            isPaused: false,
          })
          get().addActivity({
            type: 'success',
            message: 'Pipeline resumed',
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to resume pipeline'
          set({ error: message })
          get().addActivity({
            type: 'error',
            message,
          })
          throw error
        }
      },

      handleCheckpoint: async (action, data) => {
        const { checkpointData, projectId, currentPhase } = get()
        if (!checkpointData || !projectId) return

        try {
          let endpoint = ''
          let method: 'POST' | 'PATCH' = 'POST'
          let payload: Record<string, unknown> = {}

          if (currentPhase === PP.IDEATION) {
            if (action === 'approve') {
              endpoint = `${API_BASE}/projects/${projectId}/pipeline/brief/approve`
              payload = { notes: (data as Record<string, unknown>)?.notes }
            } else {
              endpoint = `${API_BASE}/projects/${projectId}/pipeline/brief`
              method = 'PATCH'
              payload = {
                edit_instructions:
                  (data as Record<string, unknown>)?.edit_instructions ||
                  'Please revise the brief based on feedback.',
                specific_sections:
                  (data as Record<string, unknown>)?.specific_sections || [],
              }
            }
          } else if (currentPhase === PP.SCRIPT_GENERATION) {
            if (action === 'approve') {
              endpoint = `${API_BASE}/projects/${projectId}/pipeline/resume`
            } else {
              endpoint = `${API_BASE}/projects/${projectId}/pipeline/retry`
              payload = { phase: 'script_generation' }
            }
          } else {
            if (action === 'approve') {
              endpoint = `${API_BASE}/projects/${projectId}/pipeline/assets/approve`
              payload = { notes: (data as Record<string, unknown>)?.notes }
            } else {
              endpoint = `${API_BASE}/projects/${projectId}/pipeline/assets/regenerate`
              payload = {
                asset_ids: (data as Record<string, unknown>)?.asset_ids || [],
                feedback:
                  (data as Record<string, unknown>)?.feedback ||
                  (data as Record<string, unknown>)?.reason,
              }
            }
          }

          const response = await fetch(endpoint, {
            method,
            headers: {
              'Content-Type': 'application/json',
              ...withAuthHeaders(),
            },
            body: JSON.stringify(payload),
          })

          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`)
          }

          const responsePayload = await response.json().catch(() => ({}))
          const pipeline = responsePayload?.data?.pipeline
          if (pipeline) {
            const rawProgress = pipeline.progress || 0
            const progress = rawProgress <= 1 ? rawProgress * 100 : rawProgress
            const nextPhase = normalizePhase(pipeline.current_phase)
            const checkpointPhase = resolveCheckpointPhase(pipeline)
            const mutationData = (data as Record<string, unknown> | undefined) || {}
            const rawCheckpointData = pipeline.checkpoint_data
            const rawAssetIds = Array.isArray(mutationData.asset_ids)
              ? mutationData.asset_ids.map(String)
              : []

            set((state) => ({
              status: pipeline.status as PipelineStatusType,
              currentPhase: nextPhase,
              progress,
              isRunning: pipeline.status === PipelineStatus.RUNNING,
              isPaused: pipeline.status === PipelineStatus.PAUSED,
              checkpointData: buildCheckpointData(checkpointPhase, progress, state, rawCheckpointData),
              assets:
                currentPhase === PP.ASSET_GENERATION
                  ? state.assets.map((asset) => {
                      const shouldUpdate =
                        rawAssetIds.length === 0 || rawAssetIds.includes(asset.id)
                      if (!shouldUpdate) return asset

                      const statusValue = action === 'approve' ? 'approved' : 'generating'
                      return {
                        ...asset,
                        metadata: {
                          ...asset.metadata,
                          status: statusValue,
                        },
                      }
                    })
                  : state.assets,
            }))
          }

          get().addActivity({
            type: 'info',
            message: `Checkpoint action: ${action}`,
            details: data as Record<string, unknown>,
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Checkpoint action failed'
          get().addActivity({
            type: 'error',
            message,
          })
          throw error
        }
      },

      fetchStatus: async (projectId) => {
        try {
          const response = await fetch(`${API_BASE}/projects/${projectId}/pipeline/status`, {
            headers: {
              ...withAuthHeaders(),
            },
          })

          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`)
          }

          const pipeline = await response.json()
          const rawProgress = pipeline.progress || 0
          const progress = rawProgress <= 1 ? rawProgress * 100 : rawProgress
          const nextPhase = normalizePhase(pipeline.current_phase)
          const checkpointPhase = resolveCheckpointPhase(pipeline)
          const rawCheckpointData = pipeline.checkpoint_data
          
          set((state) => ({
            ...state,
            projectId,
            status: pipeline.status as PipelineStatusType,
            currentPhase: nextPhase,
            progress,
            checkpointData: buildCheckpointData(checkpointPhase, progress, state, rawCheckpointData),
            isRunning: pipeline.status === PipelineStatus.RUNNING,
            isPaused: pipeline.status === PipelineStatus.PAUSED,
          }))
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to fetch pipeline status'
          set({ error: message })
        }
      },

      onPhaseChange: (phase) => {
        const phaseIndex = PHASE_ORDER.indexOf(String(phase))
        const progress = ((phaseIndex + 1) / PHASE_ORDER.length) * 100
        
        set({ currentPhase: phase as PipelinePhase, progress: phaseIndex >= 0 ? progress : get().progress })
        get().addActivity({
          type: 'info',
          message: `Phase changed to: ${phase}`,
        })
      },

      onProgressUpdate: (progress) => set({ progress: Math.max(0, Math.min(progress, 100)) }),

      onAssetGenerated: (asset) => {
        set((state) => ({ assets: upsertById(state.assets, asset) }))
        get().addActivity({
          type: 'success',
          message: `Asset generated: ${asset.type}`,
        })
      },

      onShotComplete: (shot) => {
        set((state) => ({
          shots: upsertById(state.shots, shot),
        }))
        get().addActivity({
          type: 'success',
          message: `Shot ${shot.sequence} completed`,
        })
      },

      onCostUpdated: (cost) => {
        set({ cost: Math.max(0, Number(cost) || 0) })
      },

      onTimeEstimateUpdated: (seconds) => {
        set({ estimatedTime: Math.max(0, Number(seconds) || 0) })
      },

      onCheckpointReached: (checkpointData) => {
        set({ checkpointData })
        get().addActivity({
          type: 'warning',
          message: 'Checkpoint reached - awaiting decision',
        })
      },

      // New actions for granular progress tracking
      onShotProgressUpdate: (shotId, status) => {
        set((state) => ({
          shotProgress: {
            ...state.shotProgress,
            [shotId]: {
              ...state.shotProgress[shotId],
              id: shotId,
              ...status,
            },
          },
        }))
      },

      onCurrentOperationUpdate: (operation) => {
        set({ currentOperation: operation })
      },

      onShotGenerationStarted: (payload) => {
        const { shot_id, shot_index, total_shots, phase, label } = payload

        // Update shot progress
        get().onShotProgressUpdate(shot_id, { status: 'generating' })

        // Update current operation
        set({
          currentOperation: {
            type: phase === 'video_generation' ? 'video' : 'frame',
            itemId: shot_id,
            label,
            progress: Math.round(((shot_index + 1) / total_shots) * 100),
            phase,
          },
        })

        get().addActivity({
          type: 'info',
          message: `Generating ${label}...`,
        })
      },

      onPhaseItemProgress: (payload) => {
        const { phase, item_type, item_id, item_name, current_item, total_items, status } = payload

        // Update current operation
        set({
          currentOperation: {
            type: item_type as CurrentOperation['type'],
            itemId: item_id,
            label: item_name,
            progress: Math.round(((current_item + 1) / total_items) * 100),
            phase,
          },
        })

        // Add activity for significant progress
        if (status === 'generating') {
          get().addActivity({
            type: 'info',
            message: `Generating ${item_name}...`,
          })
        }
      },

      reset: () => set(initialState),
    }),
    { name: 'PipelineStore' }
  )
)
