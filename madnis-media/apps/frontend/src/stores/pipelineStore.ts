import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import { upsertById } from '@/lib/listState'
import { generateId } from '@/lib/utils'
import {
  normalizePipelineScope,
  pipelineService,
  type LiveGenerationContract,
  type PipelineCheckpointAction,
  type PipelineResponse,
  type PipelineScopeContract,
} from '@/services/pipelineService'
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
import { PipelinePhase as PP, PipelineStatus, PIPELINE_PHASE_ORDER } from '@madnis-media/shared'
import {
  applyPipelineStatusSeed,
  deriveCurrentOperation,
  deriveShotProgress,
  mergeLiveGenerations,
  type PipelineRealtimeSnapshot,
} from '@/hooks/pipelineRealtimeStoreState'

export type PipelineScope = PipelineScopeContract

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
  checkpointRequired: string | null
  error: string | null
  errorSeverity: 'fatal' | 'warning' | 'info' | null
  liveGenerations: LiveGenerationContract[]
  // New state for granular progress tracking
  shotProgress: Record<string, ShotProgress>
  currentOperation: CurrentOperation | null
  // State reconciliation
  highestStatusRevision: number
  // Staged execution state
  scope: PipelineScope | null
  currentStage: string | null
  completedStages: string[]
  // Existing actions
  setStatus: (status: PipelineStatusType | null) => void
  setProgress: (progress: number) => void
  setError: (error: string | null) => void
  setProjectId: (projectId: string | null) => void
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
  setCheckpointRequired: (phase: string | null) => void
  applyStatusSeed: (statusSeed?: PipelineResponse) => void
  upsertLiveGeneration: (item: LiveGenerationContract) => void
  clearRealtimeTransientState: () => void
  reset: () => void
  // New actions for granular progress
  onShotProgressUpdate: (shotId: string, status: Partial<ShotProgress>) => void
  onCurrentOperationUpdate: (operation: CurrentOperation | null) => void
  onShotGenerationStarted: (payload: { shot_id: string; shot_index: number; total_shots: number; phase: string; label: string }) => void
  onPhaseItemProgress: (payload: { phase: string; item_type: string; item_id: string; item_name: string; current_item: number; total_items: number; status: string }) => void
  // Staged execution actions
  setScope: (scope: PipelineScope) => void
  setCurrentStage: (stage: string) => void
  addCompletedStage: (stage: string) => void
}

function normalizePhase(value: unknown): PipelinePhase | null {
  const phase = String(value || '')
  return (PIPELINE_PHASE_ORDER as string[]).includes(phase) ? (phase as PipelinePhase) : null
}

function normalizePipelineProgressValue(value: number | null | undefined): number {
  const rawProgress = Number(value || 0)
  return rawProgress <= 1 ? rawProgress * 100 : rawProgress
}

interface PipelineStateFallback {
  scope: PipelineScope | null
  currentStage: string | null
  completedStages: string[]
}

function resolveCompletedStages(value: string[] | undefined, fallback: string[]): string[] {
  return value && value.length > 0 ? value : fallback
}

function buildPipelineStateUpdate(
  pipeline: PipelineResponse,
  fallback: PipelineStateFallback
): Pick<
  PipelineState,
  | 'status'
  | 'currentPhase'
  | 'progress'
  | 'isRunning'
  | 'isPaused'
  | 'highestStatusRevision'
  | 'scope'
  | 'currentStage'
  | 'completedStages'
> {
  return {
    status: pipeline.status as PipelineStatusType,
    currentPhase: normalizePhase(pipeline.current_phase),
    progress: normalizePipelineProgressValue(pipeline.progress),
    isRunning: pipeline.status === PipelineStatus.RUNNING,
    isPaused: pipeline.status === PipelineStatus.PAUSED,
    highestStatusRevision: Number(pipeline.status_revision ?? 0),
    scope: normalizePipelineScope(pipeline.scope) ?? fallback.scope,
    currentStage: pipeline.current_stage || fallback.currentStage,
    completedStages: resolveCompletedStages(pipeline.completed_stages, fallback.completedStages),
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
  checkpointRequired: null,
  error: null,
  errorSeverity: null,
  liveGenerations: [],
  shotProgress: {},
  currentOperation: null,
  highestStatusRevision: 0,
  scope: null,
  currentStage: null,
  completedStages: [] as string[],
}

function applyRealtimeSnapshot(snapshot: PipelineRealtimeSnapshot): Partial<PipelineState> {
  return {
    currentPhase: normalizePhase(snapshot.currentPhase),
    progress: snapshot.progress,
    checkpointRequired: snapshot.checkpointRequired,
    error: snapshot.pipelineError,
    estimatedTime: snapshot.estimatedTimeRemaining,
    cost: snapshot.totalCost,
    liveGenerations: snapshot.liveGenerations,
    currentOperation: deriveCurrentOperation(snapshot.liveGenerations),
    shotProgress: deriveShotProgress(snapshot.liveGenerations),
  }
}

export const usePipelineStore = create<PipelineState>()(
  devtools(
    (set, get) => ({
      ...initialState,

      setStatus: (status) => set({ status }),
      setProgress: (progress) => set({ progress }),
      setError: (error) => set({ error, errorSeverity: error ? 'warning' : null }),
      setProjectId: (projectId) => {
        const current = get().projectId
        if (projectId !== current) {
          set({ projectId, highestStatusRevision: 0 })
        } else {
          set({ projectId })
        }
      },
      setCheckpointRequired: (checkpointRequired) => set({ checkpointRequired }),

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
        set({ error: null, errorSeverity: null, projectId, isRunning: true, progress: 1, currentOperation: { type: 'script', itemId: '', label: 'Pipeline starting...', progress: 0 } })
        try {
          const pipeline = await pipelineService.startPipeline(projectId)
          set(
            buildPipelineStateUpdate(pipeline, {
              scope: null,
              currentStage: null,
              completedStages: [],
            })
          )

          get().addActivity({
            type: 'success',
            message: 'Pipeline started successfully',
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to start pipeline'
          set({ error: message, errorSeverity: 'fatal', isRunning: false, progress: 0, currentOperation: null })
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
          const pipeline = await pipelineService.pausePipeline(projectId)
          set(
            buildPipelineStateUpdate(pipeline, {
              scope: get().scope,
              currentStage: get().currentStage,
              completedStages: get().completedStages,
            })
          )
          get().addActivity({
            type: 'warning',
            message: 'Pipeline paused',
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to pause pipeline'
          set({ error: message, errorSeverity: 'warning' })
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
          const pipeline = await pipelineService.resumePipeline(projectId)
          set(
            buildPipelineStateUpdate(pipeline, {
              scope: get().scope,
              currentStage: get().currentStage,
              completedStages: get().completedStages,
            })
          )
          get().addActivity({
            type: 'success',
            message: 'Pipeline resumed',
          })
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to resume pipeline'
          set({ error: message, errorSeverity: 'warning' })
          get().addActivity({
            type: 'error',
            message,
          })
          throw error
        }
      },

      handleCheckpoint: async (action, data) => {
        const { checkpointData, projectId, currentPhase } = get()
        const checkpointPhase = checkpointData?.phase || currentPhase
        if (!projectId) {
          throw new Error('No project selected')
        }
        if (!checkpointData) {
          throw new Error('No active checkpoint - please wait for checkpoint to be reached')
        }
        if (!checkpointPhase) {
          throw new Error('No checkpoint phase available')
        }

        try {
          const mutationData = (data as Record<string, unknown> | undefined) || {}
          const pipeline = await pipelineService.resolveCheckpointAction(
            projectId,
            checkpointPhase as PipelinePhase,
            (action === 'approve' ? 'approve' : 'reject') as PipelineCheckpointAction,
            mutationData
          )
          const rawAssetIds = Array.isArray(mutationData.asset_ids)
            ? mutationData.asset_ids.map(String)
            : []

          set((state) => ({
            ...buildPipelineStateUpdate(pipeline, {
              scope: state.scope,
              currentStage: state.currentStage,
              completedStages: state.completedStages,
            }),
            checkpointData:
              pipeline.status === PipelineStatus.CHECKPOINT
                ? state.checkpointData
                : null,
            assets:
              checkpointPhase === PP.ASSET_GENERATION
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
          const pipeline = await pipelineService.getPipelineStatus(projectId)
          const checkpointPhase = normalizePhase(
            pipeline.checkpoint_required || pipeline.current_phase
          )
          
          set((state) => ({
            projectId,
            ...buildPipelineStateUpdate(pipeline, {
              scope: state.scope,
              currentStage: state.currentStage,
              completedStages: state.completedStages,
            }),
            checkpointData:
              pipeline.status === PipelineStatus.CHECKPOINT && checkpointPhase
                ? state.checkpointData && state.checkpointData.phase === checkpointPhase
                  ? state.checkpointData
                  : {
                      phase: checkpointPhase,
                      progress: normalizePipelineProgressValue(pipeline.progress),
                      shots: state.shots,
                      assets: state.assets,
                      decisions: {},
                      timestamp: new Date().toISOString(),
                    }
                : null,
          }))
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Failed to fetch pipeline status'
          set({ error: message, errorSeverity: 'info' })
        }
      },

      onPhaseChange: (phase) => {
        const phaseIndex = (PIPELINE_PHASE_ORDER as string[]).indexOf(String(phase))
        const progress = ((phaseIndex + 1) / PIPELINE_PHASE_ORDER.length) * 100
        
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
        set({ checkpointData, checkpointRequired: checkpointData.phase })
        get().addActivity({
          type: 'warning',
          message: 'Checkpoint reached - awaiting decision',
        })
      },

      applyStatusSeed: (statusSeed) =>
        set((state) => {
          // Status revision fence: skip stale seeds
          const incomingRevision = Number(statusSeed?.status_revision ?? 0)
          if (incomingRevision > 0 && incomingRevision < state.highestStatusRevision) {
            return {} // stale data, skip
          }

          const nextSnapshot = applyPipelineStatusSeed(
            {
              currentPhase: state.currentPhase,
              progress: state.progress,
              checkpointRequired: state.checkpointRequired,
              pipelineError: state.error,
              estimatedTimeRemaining: state.estimatedTime,
              totalCost: state.cost,
              liveGenerations: state.liveGenerations,
            },
            statusSeed
          )

          return {
            ...applyRealtimeSnapshot(nextSnapshot),
            highestStatusRevision: Math.max(state.highestStatusRevision, incomingRevision),
          }
        }),

      upsertLiveGeneration: (item) =>
        set((state) => {
          const liveGenerations = mergeLiveGenerations(state.liveGenerations, [item])
          return {
            liveGenerations,
            currentOperation: deriveCurrentOperation(liveGenerations),
            shotProgress: deriveShotProgress(liveGenerations),
          }
        }),

      clearRealtimeTransientState: () =>
        set((state) => ({
          liveGenerations: [],
          checkpointRequired: null,
          error: null,
          errorSeverity: null,
          estimatedTime: 0,
          currentOperation: null,
          shotProgress: {},
          cost: state.cost,
        })),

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

      // Staged execution actions
      setScope: (scope) => set({ scope }),

      setCurrentStage: (stage) => set({ currentStage: stage }),

      addCompletedStage: (stage) =>
        set((state) => ({
          completedStages: state.completedStages.includes(stage)
            ? state.completedStages
            : [...state.completedStages, stage],
        })),

      reset: () => set(initialState),
    }),
    { name: 'PipelineStore' }
  )
)

// ============================================================================
// Selectors — use these instead of subscribing to the full store
// ============================================================================
export const selectIsRunning = (s: PipelineState) => s.isRunning
export const selectProgress = (s: PipelineState) => s.progress
export const selectCurrentPhase = (s: PipelineState) => s.currentPhase
export const selectStatus = (s: PipelineState) => s.status
export const selectShotProgress = (s: PipelineState) => s.shotProgress
export const selectCurrentOperation = (s: PipelineState) => s.currentOperation
export const selectCheckpointData = (s: PipelineState) => s.checkpointData
export const selectLiveGenerations = (s: PipelineState) => s.liveGenerations
export const selectScope = (s: PipelineState) => s.scope
export const selectCurrentStage = (s: PipelineState) => s.currentStage
