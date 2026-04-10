import { PipelineStatus } from '@madnis-media/shared'

import type { PipelineResponse } from '@/services/pipelineService'

export function normalizePipelineProgress(progress: unknown): number {
  const raw = Number(progress ?? 0)
  if (!Number.isFinite(raw)) return 0

  const scaled = raw > 0 && raw < 1 ? raw * 100 : raw
  return Math.max(0, Math.min(scaled, 100))
}

export function isTerminalPipelineStatus(status: PipelineStatus | null | undefined): boolean {
  return (
    status === PipelineStatus.COMPLETED ||
    status === PipelineStatus.FAILED ||
    status === PipelineStatus.CANCELLED
  )
}

export function isBoundaryPipelineStatus(status: PipelineStatus | null | undefined): boolean {
  return (
    status === PipelineStatus.STAGE_COMPLETE ||
    status === PipelineStatus.SCOPE_REACHED
  )
}

export function shouldClearLiveGenerationsFromSeed(
  statusSeed?: Pick<PipelineResponse, 'status' | 'live_generations'>
): boolean {
  if (!statusSeed) return false
  if (Array.isArray(statusSeed.live_generations) && statusSeed.live_generations.length > 0) {
    return false
  }

  return (
    statusSeed.status === PipelineStatus.PAUSED ||
    statusSeed.status === PipelineStatus.CHECKPOINT ||
    isBoundaryPipelineStatus(statusSeed.status) ||
    isTerminalPipelineStatus(statusSeed.status)
  )
}